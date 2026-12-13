"""Repository for UserPreference CRUD operations.

Exposed via ``GET /api/v1/users/me/preferences`` and
``PUT /api/v1/users/me/preferences``.
"""

import uuid
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.allergens import normalize_allergens
from app.models.user import DietaryPreference, UserPreference


def normalize_excluded_allergens(values: list[str]) -> list[str]:
    """Map raw allergen input strings to EUAllergen canonical keys (enum names).

    Delegates to :func:`app.core.allergens.normalize_allergens` in non-strict
    mode, so unrecognized strings are skipped rather than raising.  Accepts
    Vietnamese names, English names or the full ``EUAllergen`` value and
    normalizes them to canonical enum keys.  Composite groups such as
    ``"Hải sản"`` expand to multiple allergens (``[CRUSTACEANS, MOLLUSCS,
    FISH]``). Duplicates are removed while preserving first-seen order.
    """
    return normalize_allergens(values, strict=False)


async def get_by_user_id(db: AsyncSession, user_id: uuid.UUID) -> UserPreference | None:
    """Read the preference row for a user, or None when not set yet."""
    stmt = select(UserPreference).where(UserPreference.user_id == user_id)
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


class _UnsetType:
    """Sentinel type distinguishing omitted fields from explicit ``None``."""


_UNSET = _UnsetType()


async def create_or_update(
    db: AsyncSession,
    user_id: uuid.UUID,
    *,
    preferred_categories: list[str] | None = None,
    dietary_preference: DietaryPreference | None = None,
    excluded_allergens: list[str] | None = None,
    max_budget: Decimal | None | _UnsetType = _UNSET,
) -> UserPreference:
    """Create (if missing) or partially update a user's preference row.

    ``excluded_allergens`` is always normalized to EUAllergen canonical keys
    before persisting, keeping the allergen hard-invariant stable across the
    platform (Guardrail #7).

    Pass ``max_budget=None`` explicitly to clear a previously saved budget;
    omit ``max_budget`` (leaving ``_UNSET``) to preserve the existing value.
    """
    pref = await get_by_user_id(db, user_id)
    if pref is None:
        resolved_budget: Decimal | None = None if isinstance(max_budget, _UnsetType) else max_budget
        pref = UserPreference(
            user_id=user_id,
            preferred_categories=[c.upper() for c in (preferred_categories or [])],
            dietary_preference=dietary_preference or DietaryPreference.NONE,
            excluded_allergens=normalize_excluded_allergens(excluded_allergens or []),
            max_budget=resolved_budget,
        )
        db.add(pref)
    else:
        if preferred_categories is not None:
            pref.preferred_categories = [c.upper() for c in preferred_categories]
        if dietary_preference is not None:
            pref.dietary_preference = dietary_preference
        if excluded_allergens is not None:
            pref.excluded_allergens = normalize_excluded_allergens(excluded_allergens)
        if not isinstance(max_budget, _UnsetType):
            pref.max_budget = max_budget
    await db.commit()
    await db.refresh(pref)
    return pref
