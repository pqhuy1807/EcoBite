"""Pydantic schemas for user dietary preferences and allergen exclusions.

Validators normalize ``excluded_allergens`` via ``normalize_allergens(..., strict=True)``
(AGENTS.md Guardrail #6 — canonical 14 EU FIC allergens) and validate
``preferred_categories`` against ``ItemCategory``.
"""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.allergens import normalize_allergens
from app.models.menu_item import ItemCategory
from app.models.user import DietaryPreference


def _validate_categories(values: list[str] | None) -> list[str]:
    """Uppercase, deduplicate and validate category strings against ItemCategory."""
    if values is None:
        return []
    seen: set[str] = set()
    result: list[str] = []
    for raw in values:
        cat = raw.strip().upper()
        if not cat:
            continue
        try:
            ItemCategory[cat]
        except KeyError as exc:
            raise ValueError(
                f"Invalid category '{raw}'. Valid categories: "
                f"{', '.join(c.name for c in ItemCategory)}"
            ) from exc
        if cat not in seen:
            seen.add(cat)
            result.append(cat)
    return result


def _validate_excluded_allergens(values: list[str] | None) -> list[str]:
    """Normalize allergen inputs to canonical EUAllergen keys (strict mode)."""
    if values is None:
        return []
    return normalize_allergens(values, strict=True)


class UserPreferenceBase(BaseModel):
    preferred_categories: Annotated[
        list[str],
        Field(
            default_factory=list,
            description="List of favorite categories, e.g. ['RICE', 'NOODLES', 'BAKERY']",
        ),
    ]
    dietary_preference: DietaryPreference = Field(
        default=DietaryPreference.NONE,
        description="Dietary lifestyle: NONE, VEGAN, VEGETARIAN",
    )
    excluded_allergens: Annotated[
        list[str],
        Field(
            default_factory=list,
            description=(
                "Hard SQL filter list of allergens to avoid " "(e.g. ['Đậu phộng', 'Hải sản'])"
            ),
        ),
    ]
    max_budget: Decimal | None = Field(
        default=None,
        ge=0,
        description="Preferred maximum spending per meal",
    )

    @field_validator("preferred_categories", mode="before")
    @classmethod
    def _validate_preferred_categories(cls, v: list[str] | None) -> list[str]:
        return _validate_categories(v)

    @field_validator("excluded_allergens", mode="before")
    @classmethod
    def _validate_excluded_allergens(cls, v: list[str] | None) -> list[str]:
        return _validate_excluded_allergens(v)


class UserPreferenceCreate(UserPreferenceBase):
    """Payload to create or initialize preferences."""

    pass


class UserPreferenceUpdate(BaseModel):
    """Partial preference update payload."""

    preferred_categories: list[str] | None = None
    dietary_preference: DietaryPreference | None = None
    excluded_allergens: list[str] | None = None
    max_budget: Decimal | None = Field(default=None, ge=0)

    @field_validator("preferred_categories", mode="before")
    @classmethod
    def _validate_preferred_categories_update(cls, v: list[str] | None) -> list[str] | None:
        if v is None:
            return None
        return _validate_categories(v)

    @field_validator("excluded_allergens", mode="before")
    @classmethod
    def _validate_excluded_allergens_update(cls, v: list[str] | None) -> list[str] | None:
        if v is None:
            return None
        return _validate_excluded_allergens(v)


class UserPreferenceResponse(UserPreferenceBase):
    """Output schema for user preference settings."""

    id: uuid.UUID
    user_id: uuid.UUID
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
