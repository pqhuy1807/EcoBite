"""User module endpoints (JWT-protected), including preference CRUD."""

from typing import Any

from fastapi import APIRouter, HTTPException, status

from app.api.deps import CurrentUser, DBSession
from app.models.user import User, UserRole
from app.repositories import preference_repo
from app.schemas.user import UserResponse
from app.schemas.user_preference import UserPreferenceUpdate

router = APIRouter()


@router.get("/me", response_model=UserResponse, summary="Current authenticated user")
async def read_current_user(current_user: CurrentUser) -> User:
    """Return the profile decoded from the request's bearer token."""
    return current_user


# ------------------------------------------------------------------ #
# Preference CRUD
# ------------------------------------------------------------------ #


@router.get(
    "/me/preferences",
    response_model=dict[str, Any],
    status_code=status.HTTP_200_OK,
    summary="Current user's preference profile",
)
async def read_my_preferences(
    current_user: CurrentUser,
    db: DBSession,
) -> dict[str, Any]:
    """Return the authenticated user's preference profile."""
    if current_user.role != UserRole.CONSUMER:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Chỉ khách hàng mới có thể xem hồ sơ khẩu vị",
        )
    pref = await preference_repo.get_by_user_id(db, current_user.id)
    if pref is None:
        return {
            "id": None,
            "user_id": str(current_user.id),
            "preferred_categories": [],
            "dietary_preference": "NONE",
            "excluded_allergens": [],
            "max_budget": None,
            "updated_at": None,
        }
    return {
        "id": str(pref.id),
        "user_id": str(pref.user_id),
        "preferred_categories": list(pref.preferred_categories),
        "dietary_preference": pref.dietary_preference.value,
        "excluded_allergens": list(pref.excluded_allergens),
        "max_budget": float(pref.max_budget) if pref.max_budget is not None else None,
        "updated_at": pref.updated_at.isoformat() if pref.updated_at else None,
    }


@router.put(
    "/me/preferences",
    response_model=dict[str, Any],
    status_code=status.HTTP_200_OK,
    summary="Update current user's preference profile",
)
async def update_my_preferences(
    current_user: CurrentUser,
    db: DBSession,
    *,
    payload: UserPreferenceUpdate,
) -> dict[str, Any]:
    """Create or partially update the authenticated user's preferences.

    ``excluded_allergens`` is normalized to EUAllergen canonical keys before
    persistence (Guardrail #7). Validation runs via the Pydantic schema
    (``UserPreferenceUpdate`` field validators), so invalid allergens or
    categories produce a 422 response.
    """
    if current_user.role != UserRole.CONSUMER:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Chỉ khách hàng mới có thể cập nhật hồ sơ khẩu vị",
        )

    diet = payload.dietary_preference
    if "max_budget" in payload.model_fields_set:
        pref = await preference_repo.create_or_update(
            db,
            current_user.id,
            preferred_categories=payload.preferred_categories,
            dietary_preference=diet,
            excluded_allergens=payload.excluded_allergens,
            max_budget=payload.max_budget,
        )
    else:
        pref = await preference_repo.create_or_update(
            db,
            current_user.id,
            preferred_categories=payload.preferred_categories,
            dietary_preference=diet,
            excluded_allergens=payload.excluded_allergens,
        )
    return {
        "id": str(pref.id),
        "user_id": str(pref.user_id),
        "preferred_categories": list(pref.preferred_categories),
        "dietary_preference": pref.dietary_preference.value,
        "excluded_allergens": list(pref.excluded_allergens),
        "max_budget": float(pref.max_budget) if pref.max_budget is not None else None,
        "updated_at": pref.updated_at.isoformat() if pref.updated_at else None,
    }
