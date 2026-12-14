"""AI-2 recommendation endpoints.

* ``GET /api/v1/recommendations/personalized`` — Top-K personalized,
  allergen-safe dish recommendations (Layers 1-3).
* ``POST /api/v1/dishes/search-semantic`` — natural-language Vietnamese dish
  search with Gemini Structured Output extraction + Layer 1 SQL Allergen Hard
  Filter (Guardrail #7).

Gemini setup, extraction, ranking, and deterministic fallbacks live in the
service layer; these endpoints preserve the response schemas.
"""

from fastapi import APIRouter, HTTPException, Query, status

from app.api.deps import CurrentUser, DBSession, OptionalUser
from app.models.user import UserRole
from app.schemas.recommendation import (
    DishRecommendationItem,
    PersonalizedRecommendationResponse,
    SemanticSearchRequest,
    SemanticSearchResponse,
)
from app.services.recommendation_service import RecommendationService

router = APIRouter()


def _build_recommendation_service(db: DBSession) -> RecommendationService:
    """Build the domain service without exposing Gemini details to the router."""
    return RecommendationService(db)


# ------------------------------------------------------------------ #
# Personalized recommendations (GET /recommendations/personalized)
# ------------------------------------------------------------------ #


@router.get(
    "/recommendations/personalized",
    response_model=PersonalizedRecommendationResponse,
    status_code=status.HTTP_200_OK,
    summary="Top-K personalized allergen-safe dish recommendations",
)
async def get_personalized_recommendations(
    current_user: CurrentUser,
    db: DBSession,
    lat: float = Query(..., ge=-90.0, le=90.0, description="User latitude"),
    lng: float = Query(..., ge=-180.0, le=180.0, description="User longitude"),
    radius_km: float = Query(default=3.0, ge=1.0, le=10.0, description="Search radius in km"),
    top_k: int = Query(default=3, ge=1, le=20, description="Number of results"),
) -> PersonalizedRecommendationResponse:
    """Return Top-K personalized dish recommendations.

    Only consumers may call this endpoint. The response contains dishes that
    have already passed the Layer 1 SQL Allergen Hard Filter, ranked by the
    Layer 2 heuristic score, each with a Layer 3 ``ai_justification``
    (Gemini 2.5 Flash or deterministic fallback).
    """
    if current_user.role != UserRole.CONSUMER:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Chỉ khách hàng mới có thể xem gợi ý cá nhân hóa",
        )

    service = _build_recommendation_service(db)
    result = await service.get_personalized(
        user_id=str(current_user.id),
        lat=lat,
        lng=lng,
        radius_km=radius_km,
        top_k=top_k,
    )

    items = [
        DishRecommendationItem(
            id=item["id"],
            store_id=item["store_id"],
            store_name=item["store_name"],
            name=item["name"],
            category=item["category"],
            current_price=item["current_price"],
            original_price=item["original_price"],
            is_rule_discount_active=item["is_rule_discount_active"],
            distance_meters=item["distance_meters"],
            score=item["score"],
            breakdown=item["breakdown"],
            ai_justification=item["ai_justification"],
        )
        for item in result["items"]
    ]
    return PersonalizedRecommendationResponse(
        items=items,
        total=result["total"],
        user_location=result["user_location"],
        radius_km=result["radius_km"],
        is_fallback=result.get("is_fallback", False),
    )


# ------------------------------------------------------------------ #
# Semantic dish search (POST /dishes/search-semantic)
# ------------------------------------------------------------------ #


@router.post(
    "/dishes/search-semantic",
    response_model=SemanticSearchResponse,
    status_code=status.HTTP_200_OK,
    summary="Semantic dish search from natural-language Vietnamese query",
)
async def search_semantic_dishes(
    current_user: OptionalUser,
    db: DBSession,
    payload: SemanticSearchRequest,
) -> SemanticSearchResponse:
    """Delegate Vietnamese semantic search and SQL-safe ranking to the service.

    Optional auth: anonymous callers (``current_user is None``) receive the
    same allergen-safe results, just without user-preference personalisation.
    """
    service = _build_recommendation_service(db)
    user_id = str(current_user.id) if current_user is not None else None
    result = await service.search_semantic(
        user_id=user_id,
        query=payload.query,
        lat=payload.lat,
        lng=payload.lng,
        radius_km=payload.radius_km,
    )
    return SemanticSearchResponse(**result)
