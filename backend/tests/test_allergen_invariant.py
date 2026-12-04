"""End-to-end SQL allergen exclusion invariants for both AI-2 search paths."""

from datetime import time
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.dish import Dish, DishStatus
from app.models.menu_item import DietaryType, ItemCategory, MenuItem
from app.models.store import KycStatus, Store
from app.models.user import User, UserRole
from app.repositories import preference_repo
from app.repositories.store_repo import format_point_wkt
from app.schemas.recommendation import SemanticSearchFilter
from app.services import recommendation_service as recommendation_service_module
from app.services.recommendation_service import (
    RecommendationService,
    _DishJustification,
    _JustificationBatch,
)


@pytest.fixture(autouse=True)
def _disable_unmocked_gemini(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(recommendation_service_module, "_configured_gemini_adapter", lambda: None)


@pytest.mark.asyncio
async def test_personalized_and_semantic_search_never_return_seafood_allergens(
    db_session: AsyncSession,
) -> None:
    consumer = User(
        email=f"{uuid4().hex}@ecobite.vn",
        hashed_password="not-used",
        full_name="Allergen invariant consumer",
        role=UserRole.CONSUMER,
    )
    db_session.add(consumer)
    await db_session.flush()

    store = Store(
        owner_id=consumer.id,
        name="Allergen Test Store",
        address="Test address",
        location=format_point_wkt(longitude=106.70, latitude=10.77),
        kyc_status=KycStatus.APPROVED,
    )
    db_session.add(store)
    await db_session.flush()

    base_fish_allergen = MenuItem(
        store_id=store.id,
        name="Fish sauce base",
        category=ItemCategory.NOODLES,
        original_price=Decimal("50000"),
        image_url="https://example.invalid/fish.jpg",
        base_allergens=["Fish (Cá/Nước mắm)"],
    )
    db_session.add(base_fish_allergen)
    await db_session.flush()

    def dish(
        name: str,
        *,
        allergens: list[dict[str, str]] | None = None,
        menu_item_id=None,
    ) -> Dish:
        return Dish(
            store_id=store.id,
            menu_item_id=menu_item_id,
            name=name,
            category=ItemCategory.NOODLES,
            original_price=Decimal("50000"),
            rescue_price=Decimal("25000"),
            pickup_start_time=time(10, 0),
            pickup_end_time=time(23, 59),
            total_quantity=3,
            remaining_quantity=3,
            status=DishStatus.ACTIVE,
            allergens=allergens or [],
            dietary_type=DietaryType.NON_VEGAN,
        )

    safe = dish("Pho an toan")
    shrimp = dish("Bun tom", allergens=[{"allergen": "Crustaceans (Tôm)"}])
    snail = dish("Bun oc", allergens=[{"allergen": "Molluscs (Ốc)"}])
    fish_sauce = dish("Pho nuoc mam", menu_item_id=base_fish_allergen.id)
    db_session.add_all([safe, shrimp, snail, fish_sauce])
    await preference_repo.create_or_update(
        db_session,
        consumer.id,
        excluded_allergens=["CRUSTACEANS", "MOLLUSCS", "FISH"],
    )
    await db_session.commit()

    service = RecommendationService(db_session)
    personalized = await service.get_personalized(
        user_id=str(consumer.id), lat=10.77, lng=106.70, radius_km=3.0
    )
    semantic = await service.search_semantic(
        user_id=str(consumer.id),
        query="Tìm món nước không hải sản",
        lat=10.77,
        lng=106.70,
        radius_km=3.0,
    )

    assert {item["name"] for item in personalized["items"]} == {"Pho an toan"}
    assert {item["name"] for item in semantic["items"]} == {"Pho an toan"}
    assert {"CRUSTACEANS", "MOLLUSCS", "FISH"} <= set(
        semantic["extracted_filters"].excluded_allergens
    )

    class _MemoryRedis:
        async def get(self, key: str) -> None:
            return None

        async def set(self, key: str, value: str, *, ex: int) -> bool:
            return True

    class _GeminiJustification:
        contents = ""

        async def generate_content(self, *, model: str, contents: str, config: dict) -> object:
            self.contents = contents
            return SimpleNamespace(
                parsed=_JustificationBatch(
                    justifications=[
                        _DishJustification(
                            dish_id=str(safe.id),
                            justification="Pho an toan is the nearby choice today.",
                        )
                    ]
                )
            )

    live_justifier = _GeminiJustification()
    live_personalized = await RecommendationService(
        db_session,
        gemini_client=live_justifier,
        redis_client=_MemoryRedis(),
    ).get_personalized(user_id=str(consumer.id), lat=10.77, lng=106.70, radius_km=3.0)

    class _GeminiIntent:
        async def generate_content(self, *, model: str, contents: str, config: dict) -> object:
            return SimpleNamespace(parsed=SemanticSearchFilter())

    live_semantic = await RecommendationService(
        db_session,
        gemini_client=_GeminiIntent(),
    ).search_semantic(
        user_id=str(consumer.id),
        query="Tìm món nước không hải sản",
        lat=10.77,
        lng=106.70,
        radius_km=3.0,
    )

    assert {item["name"] for item in live_personalized["items"]} == {"Pho an toan"}
    assert "Bun tom" not in live_justifier.contents
    assert "Bun oc" not in live_justifier.contents
    assert "Pho nuoc mam" not in live_justifier.contents
    assert {item["name"] for item in live_semantic["items"]} == {"Pho an toan"}
    assert live_semantic["is_fallback"] is False
