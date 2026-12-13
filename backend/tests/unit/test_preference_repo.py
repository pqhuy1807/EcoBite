"""Unit tests for preference repository and allergen normalization.

Covers:
  * ``normalize_allergens`` (all 14 EUAllergen values, Vietnamese accents /
    unaccented synonyms, composite ``"Hải sản"``, deduplication, strict mode)
  * ``expand_sql_exclusion_terms`` (no unsafe short wildcards such as ``"%ca%"``)
  * ``preference_repo.get_by_user_id`` / ``create_or_update`` create-and-update
    atomicity on SQLite
"""

from decimal import Decimal

import pytest

from app.core.allergens import (
    expand_sql_exact_terms,
    expand_sql_exclusion_terms,
    normalize_allergens,
)
from app.models.user import DietaryPreference, User, UserPreference, UserRole
from app.repositories import preference_repo
from app.schemas.nlp import EUAllergen

# --------------------------------------------------------------------------- #
# normalize_allergens
# --------------------------------------------------------------------------- #


class TestNormalizeAllergens:
    def test_all_14_eu_allergen_values(self) -> None:
        """Every EUAllergen member normalizes to itself."""
        for member in EUAllergen:
            result = normalize_allergens([member.name], strict=True)
            assert result == [member.name]

    def test_vietnamese_accented_synonyms(self) -> None:
        """Vietnamese with diacritics maps to canonical keys."""
        assert normalize_allergens(["đậu phộng"], strict=True) == ["PEANUTS"]
        assert normalize_allergens(["sữa"], strict=True) == ["MILK"]
        assert normalize_allergens(["tôm"], strict=True) == ["CRUSTACEANS"]
        assert normalize_allergens(["cá"], strict=True) == ["FISH"]
        assert normalize_allergens(["trứng"], strict=True) == ["EGGS"]

    def test_vietnamese_unaccented_synonyms(self) -> None:
        """Vietnamese without diacritics maps to the same canonical keys."""
        assert normalize_allergens(["dau phong"], strict=True) == ["PEANUTS"]
        assert normalize_allergens(["sua"], strict=True) == ["MILK"]
        assert normalize_allergens(["tom"], strict=True) == ["CRUSTACEANS"]
        assert normalize_allergens(["ca"], strict=True) == ["FISH"]
        assert normalize_allergens(["trung"], strict=True) == ["EGGS"]

    def test_peanut_variants(self) -> None:
        """\"đậu phộng\" / \"dau phong\" / \"lạc\" / \"lac\" all → PEANUTS."""
        assert normalize_allergens(["lạc"], strict=True) == ["PEANUTS"]
        assert normalize_allergens(["lac"], strict=True) == ["PEANUTS"]
        assert normalize_allergens(["đậu Phộng"], strict=True) == ["PEANUTS"]
        assert normalize_allergens(["DAU PHONG"], strict=True) == ["PEANUTS"]

    def test_composite_hai_san_expands_to_three(self) -> None:
        """\"Hải sản\" / \"hai san\" / \"seafood\" → [CRUSTACEANS, MOLLUSCS, FISH]."""
        for raw in ["Hải sản", "hai san", "seafood", "Thủy sản"]:
            result = normalize_allergens([raw], strict=True)
            assert sorted(result) == ["CRUSTACEANS", "FISH", "MOLLUSCS"]

    def test_enum_value_input(self) -> None:
        """Full EUAllergen value strings (e.g. \"Peanuts (Đậu phộng)\") resolve."""
        result = normalize_allergens(["Peanuts (Đậu phộng)"], strict=True)
        assert result == ["PEANUTS"]

    def test_deduplication_preserves_order(self) -> None:
        """Duplicate allergens are removed, first-seen order preserved."""
        result = normalize_allergens(["đậu phộng", "PEANUTS", "sữa", "Sữa", "MILK"], strict=True)
        assert result == ["PEANUTS", "MILK"]

    def test_strict_true_raises_on_unknown(self) -> None:
        """Unrecognized allergen string raises ValueError in strict mode."""
        with pytest.raises(ValueError, match="Không nhận dạng chất gây dị ứng"):
            normalize_allergens(["không tồn tại"], strict=True)

    def test_strict_false_skips_unknown(self) -> None:
        """Unrecognized strings are silently skipped in non-strict mode."""
        result = normalize_allergens(["đậu phộng", "abcxyz123", "sữa"], strict=False)
        assert result == ["PEANUTS", "MILK"]

    def test_empty_input(self) -> None:
        """Empty list returns empty list."""
        assert normalize_allergens([], strict=True) == []
        assert normalize_allergens(["", "   "], strict=True) == []


# --------------------------------------------------------------------------- #
# expand_sql_exclusion_terms
# --------------------------------------------------------------------------- #


class TestExpandSqlExclusionTerms:
    def test_no_short_unsafe_wildcards(self) -> None:
        """``expand_sql_exclusion_terms`` must not emit unsafe short tokens like \"ca\"."""
        tokens = expand_sql_exclusion_terms(["FISH"])
        # "ca" is 2 chars (< min len 3) and should never appear.
        assert "ca" not in tokens
        # Tokens must be >= 3 chars.
        assert all(len(t) >= 3 for t in tokens)

    def test_peanuts_tokens(self) -> None:
        tokens = expand_sql_exclusion_terms(["PEANUTS"])
        assert "peanuts" in tokens
        assert "dau phong" in tokens
        assert "lac" in tokens

    def test_milk_tokens(self) -> None:
        tokens = expand_sql_exclusion_terms(["MILK"])
        assert "milk" in tokens
        assert "sua" in tokens

    def test_hai_san_tokens(self) -> None:
        tokens = expand_sql_exclusion_terms(["CRUSTACEANS", "MOLLUSCS", "FISH"])
        assert "crustaceans" in tokens
        assert "molluscs" in tokens
        assert "fish" in tokens
        assert "tom" in tokens
        assert "cua" in tokens
        assert "ca" not in tokens  # too short for LIKE
        assert "nuoc mam" in tokens
        assert "nước mắm" in tokens
        assert "nuoc" not in tokens  # ambiguous single word must not pollute LIKE

        exact = expand_sql_exact_terms(["CRUSTACEANS", "MOLLUSCS", "FISH"])
        assert {"ca", "cá", "Cá", "so", "sò", "Sò", "oc", "ốc", "Ốc"} <= set(exact)

    def test_deduplicated_sorted(self) -> None:
        """Output is deduplicated and sorted."""
        tokens = expand_sql_exclusion_terms(["PEANUTS", "PEANUTS"])
        assert tokens == sorted(set(tokens))
        assert len(tokens) == len(set(tokens))


# --------------------------------------------------------------------------- #
# preference_repo CRUD
# --------------------------------------------------------------------------- #


async def _create_user(db_session, *, email: str, role: UserRole = UserRole.CONSUMER) -> User:
    user = User(
        email=email,
        hashed_password="not-used-by-tests",
        full_name="Test User",
        role=role,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest.mark.asyncio
async def test_get_by_user_id_returns_none_when_not_set(db_session) -> None:
    """Reading preferences for a user with no profile returns None."""
    user = await _create_user(db_session, email="nopref@ecobite.vn")
    pref = await preference_repo.get_by_user_id(db_session, user.id)
    assert pref is None


@pytest.mark.asyncio
async def test_create_or_update_creates_new_preference(db_session) -> None:
    """Creating a preference persists canonical allergen keys and categories."""
    user = await _create_user(db_session, email="create@ecobite.vn")
    pref = await preference_repo.create_or_update(
        db_session,
        user.id,
        excluded_allergens=["đậu phộng", "Hải sản"],
        preferred_categories=["rice", "noodles"],
        dietary_preference=DietaryPreference.VEGAN,
        max_budget=50000,
    )
    assert pref.user_id == user.id
    # Canonical EUAllergen keys, composite expanded, deduplicated.
    assert sorted(pref.excluded_allergens) == [
        "CRUSTACEANS",
        "FISH",
        "MOLLUSCS",
        "PEANUTS",
    ]
    assert pref.preferred_categories == ["RICE", "NOODLES"]
    assert pref.dietary_preference == DietaryPreference.VEGAN
    assert pref.max_budget == 50000


@pytest.mark.asyncio
async def test_create_or_update_updates_existing(db_session) -> None:
    """Updating an existing preference mutates only provided fields."""
    user = await _create_user(db_session, email="update@ecobite.vn")
    # Create.
    await preference_repo.create_or_update(
        db_session,
        user.id,
        excluded_allergens=["sữa"],
        preferred_categories=["RICE"],
        dietary_preference=DietaryPreference.NONE,
    )
    # Partial update — only excluded_allergens changes.
    pref = await preference_repo.create_or_update(
        db_session,
        user.id,
        excluded_allergens=["tôm"],
    )
    assert pref.excluded_allergens == ["CRUSTACEANS"]
    assert pref.preferred_categories == ["RICE"]  # preserved
    assert pref.dietary_preference == DietaryPreference.NONE  # preserved


@pytest.mark.asyncio
async def test_create_or_update_normalizes_vietnamese_allergens(db_session) -> None:
    """Persisted excluded_allergens are canonical EUAllergen keys."""
    user = await _create_user(db_session, email="normalize@ecobite.vn")
    pref = await preference_repo.create_or_update(
        db_session,
        user.id,
        excluded_allergens=["đậu phộng", "dau phong", "lac"],
    )
    # All map to PEANUTS → deduplicated to one entry.
    assert pref.excluded_allergens == ["PEANUTS"]

    get_pref = await preference_repo.get_by_user_id(db_session, user.id)
    assert get_pref is not None
    assert get_pref.excluded_allergens == ["PEANUTS"]


@pytest.mark.asyncio
async def test_create_or_update_invalid_category_raises(db_session) -> None:
    """Invalid category raises ValueError from schema validation (API layer)."""
    from app.schemas.user_preference import UserPreferenceCreate

    with pytest.raises(ValueError, match="Invalid category"):
        UserPreferenceCreate(preferred_categories=["NOT_A_CATEGORY"])


@pytest.mark.asyncio
async def test_preference_one_to_one_uniqueness(db_session) -> None:
    """Only one preference row per user (unique constraint on user_id)."""
    user = await _create_user(db_session, email="unique@ecobite.vn")
    await preference_repo.create_or_update(db_session, user.id, excluded_allergens=["sữa"])
    await preference_repo.create_or_update(db_session, user.id, excluded_allergens=["tôm"])
    from sqlalchemy import select as _select

    prefs = await db_session.execute(
        _select(UserPreference).where(UserPreference.user_id == user.id)
    )
    rows = prefs.scalars().all()
    assert len(rows) == 1


@pytest.mark.asyncio
async def test_create_or_update_max_budget_preserve_and_clear_to_none(db_session) -> None:
    """Omitting max_budget preserves it; passing max_budget=None clears it to None."""
    user = await _create_user(db_session, email="budget-clear@ecobite.vn")
    pref = await preference_repo.create_or_update(
        db_session,
        user.id,
        max_budget=Decimal("50000"),
        preferred_categories=["RICE"],
    )
    assert pref.max_budget == Decimal("50000")

    # Omitted max_budget preserves existing value
    pref = await preference_repo.create_or_update(
        db_session,
        user.id,
        dietary_preference=DietaryPreference.VEGAN,
    )
    assert pref.max_budget == Decimal("50000")
    assert pref.dietary_preference == DietaryPreference.VEGAN

    # Explicit max_budget=None clears it
    pref = await preference_repo.create_or_update(
        db_session,
        user.id,
        max_budget=None,
    )
    assert pref.max_budget is None
    assert pref.dietary_preference == DietaryPreference.VEGAN


__all__ = [
    "TestNormalizeAllergens",
    "TestExpandSqlExclusionTerms",
]
