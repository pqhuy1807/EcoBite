"""Repository for recommendation candidate selection (Layer 1).

Implements AGENTS.md Guardrail #7: allergen filtering is executed **entirely
in SQL** via ``WHERE NOT EXISTS`` clauses over BOTH ``dishes.allergens`` and
``menu_items.base_allergens`` (LEFT OUTER JOIN correlation).  No post-query
Python filtering is relied upon — allergen safety is a hard data-layer
invariant.

Dual-dialect support:
  * PostgreSQL: ``jsonb_array_elements`` / ``jsonb_array_elements_text`` for
    allergen JSON inspection + PostGIS ``ST_DWithin`` for geo-radius.
  * SQLite (in-memory tests): ``json_each`` for allergen JSON inspection +
    Haversine formula for geo-radius parity.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time
from typing import Any

from geoalchemy2 import Geography
from geoalchemy2.functions import ST_Distance, ST_DWithin
from sqlalchemy import (
    and_,
    cast,
    column,
    exists,
    func,
    literal,
    not_,
    or_,
    select,
    true,
)
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.allergens import expand_sql_exact_terms, expand_sql_exclusion_terms
from app.core.time import to_vietnam_time
from app.models.dish import Dish, DishStatus
from app.models.menu_item import DietaryType, ItemCategory, MenuItem
from app.models.store import KycStatus, Store
from app.models.user import DietaryPreference
from app.repositories.store_repo import haversine_distance_meters, parse_point_wkt


@dataclass
class SafeDishCandidate:
    """A dish that has passed the Layer 1 SQL Allergen Hard Filter."""

    dish: Dish
    distance_meters: float
    store: Store


def _dialect_name(db: AsyncSession) -> str:
    bind = db.bind or getattr(db, "_bind", None)
    return bind.dialect.name if bind is not None else ""


def _now_vn(current_time_vn: datetime | time | None) -> time:
    """Resolve the current Asia/Ho_Chi_Minh time-of-day for pickup-window checks."""
    return to_vietnam_time(current_time_vn)


def _build_allergen_match_conditions(
    text_expr: Any,
    tokens: list[str],
    exact_tokens: list[str],
) -> list[Any]:
    """Build SQL LIKE and exact-match predicates for allergen exclusion.

    SQLite's built-in ``LOWER()`` only lowercases ASCII letters, so tokens
    containing uppercase non-ASCII Vietnamese letters (e.g. ``Đ``, ``Ố``) also
    emit a direct ``LIKE`` predicate.  Short 2-char labels (``Cá``, ``Sò``,
    ``Ốc``, ``Mè``) use exact ``IN (...)`` matching to avoid substring
    collisions such as ``"Cà phê sữa"``.
    """
    conds: list[Any] = []
    lower_expr = func.lower(text_expr)
    for token in tokens:
        conds.append(lower_expr.like(f"%{token}%"))
        if any(not ch.isascii() and ch.isupper() for ch in token):
            conds.append(text_expr.like(f"%{token}%"))
    if exact_tokens:
        trimmed = func.trim(text_expr)
        conds.append(func.lower(trimmed).in_(exact_tokens))
        conds.append(trimmed.in_(exact_tokens))
    return conds


def _build_allergen_not_exists_clauses(
    dialect: str,
    tokens: list[str],
    exact_tokens: list[str] | None = None,
) -> list[Any]:
    """Build ``NOT EXISTS`` SQL clauses excluding dishes with any matching allergen.

    Two sources are checked independently (both must pass — a dish is unsafe if
    it declares the allergen in *either* source):

    1. ``dishes.allergens`` — array of ``{"allergen": "...", ...}`` objects.
    2. ``menu_items.base_allergens`` — array of allergen strings, correlated
       via ``menu_items.id = dishes.menu_item_id`` (LEFT OUTER JOIN semantics:
       dishes without a menu item never match this clause and therefore pass).
    """
    resolved_exact = list(exact_tokens or [])
    if not tokens and not resolved_exact:
        return []

    clauses: list[Any] = []

    # --- Clause 1: dishes.allergens (array of objects with "allergen" field) ---
    jt: Any
    text_expr: Any
    if dialect == "sqlite":
        jt = func.json_each(Dish.allergens)
        text_expr = func.json_extract(column("value"), "$.allergen")
    else:
        jt = func.jsonb_array_elements(Dish.allergens).table_valued("value").lateral()
        text_expr = func.jsonb_extract_path_text(jt.c.value, "allergen")

    token_conds = _build_allergen_match_conditions(text_expr, tokens, resolved_exact)
    subq = select(literal("1")).select_from(jt).where(or_(*token_conds))
    clauses.append(not_(exists(subq)))

    # --- Clause 2: menu_items.base_allergens (array of strings) ---
    jt2: Any
    text_expr2: Any
    if dialect == "sqlite":
        jt2 = func.json_each(MenuItem.base_allergens)
        text_expr2 = column("value")
        token_conds2 = _build_allergen_match_conditions(text_expr2, tokens, resolved_exact)
        subq2 = (
            select(literal("1"))
            .select_from(jt2)
            .where(
                and_(
                    MenuItem.id == Dish.menu_item_id,
                    or_(*token_conds2),
                )
            )
        )
    else:
        jt2 = (
            func.jsonb_array_elements_text(MenuItem.base_allergens).table_valued("value").lateral()
        )
        text_expr2 = jt2.c.value
        token_conds2 = _build_allergen_match_conditions(text_expr2, tokens, resolved_exact)
        subq2 = (
            select(literal("1"))
            .select_from(MenuItem)
            .join(jt2, true())
            .where(
                and_(
                    MenuItem.id == Dish.menu_item_id,
                    or_(*token_conds2),
                )
            )
        )
    clauses.append(not_(exists(subq2)))

    return clauses


def _build_postgresql_candidates_stmt(
    *,
    lat: float,
    lng: float,
    radius_km: float,
    conditions: list[Any],
    limit: int,
) -> Any:
    """Build the PostGIS candidate query for PostgreSQL."""
    max_distance_m = radius_km * 1000.0
    user_geo = cast(func.ST_SetSRID(func.ST_MakePoint(lng, lat), 4326), Geography(srid=4326))
    store_geo = cast(Store.location, Geography(srid=4326))
    pg_conditions = [*conditions, ST_DWithin(store_geo, user_geo, max_distance_m)]
    dist_expr = ST_Distance(store_geo, user_geo).label("distance_meters")
    return (
        select(Dish, dist_expr, Store)
        .join(Store, Dish.store_id == Store.id)
        .where(and_(*pg_conditions))
        .options(selectinload(Dish.store))
        .order_by(dist_expr)
        .limit(limit)
    )


async def fetch_safe_candidates(
    db: AsyncSession,
    *,
    lat: float,
    lng: float,
    radius_km: float,
    current_time_vn: datetime | time | None = None,
    excluded_allergens: list[str] | None = None,
    dietary_preference: DietaryPreference = DietaryPreference.NONE,
    categories: list[ItemCategory] | None = None,
    limit: int = 100,
) -> list[SafeDishCandidate]:
    """Layer 1 — SQL candidate selection with hard safety filters.

    All filters are applied directly in SQL:

      * ``Store.kyc_status == APPROVED``
      * ``Dish.status == ACTIVE``
      * ``Dish.remaining_quantity > 0`` (anti-over-selling)
      * Active pickup window: now (Asia/Ho_Chi_Minh) <= ``pickup_end_time``
      * Allergen hard invariant: ``WHERE NOT EXISTS`` over BOTH
        ``dishes.allergens`` and ``menu_items.base_allergens``
      * ``dietary_preference`` matching (when not ``NONE``)
      * Optional category filter
      * Geo-radius: PostGIS ``ST_DWithin`` (PostgreSQL) / Haversine (SQLite)

    Args:
        db: Async SQLAlchemy session.
        lat / lng: User location (WGS84).
        radius_km: Search radius in kilometres.
        current_time_vn: Current time in Asia/Ho_Chi_Minh (defaults to now).
        excluded_allergens: Canonical EUAllergen names to exclude.
        dietary_preference: Dietary constraint (NONE / VEGAN / VEGETARIAN).
        categories: Optional allowed categories.
        limit: Max number of candidates to return.

    Returns:
        List of ``SafeDishCandidate`` sorted by distance (ascending).
    """
    dialect = _dialect_name(db)
    max_distance_m = radius_km * 1000.0
    now = _now_vn(current_time_vn)
    tokens = expand_sql_exclusion_terms(excluded_allergens or [])
    exact_tokens = expand_sql_exact_terms(excluded_allergens or [])

    conditions: list[Any] = [
        Dish.status == DishStatus.ACTIVE,
        Dish.remaining_quantity > 0,
        Dish.pickup_end_time >= now,
        Store.kyc_status == KycStatus.APPROVED,
    ]

    if dietary_preference == DietaryPreference.VEGAN:
        conditions.append(Dish.dietary_type == DietaryType.VEGAN)
    elif dietary_preference == DietaryPreference.VEGETARIAN:
        conditions.append(Dish.dietary_type.in_([DietaryType.VEGAN, DietaryType.VEGETARIAN]))

    if categories:
        conditions.append(Dish.category.in_(categories))

    conditions.extend(_build_allergen_not_exists_clauses(dialect, tokens, exact_tokens))

    if dialect == "postgresql":
        stmt = _build_postgresql_candidates_stmt(
            lat=lat,
            lng=lng,
            radius_km=radius_km,
            conditions=conditions,
            limit=limit,
        )
        result = await db.execute(stmt)
        return [
            SafeDishCandidate(dish=dish, distance_meters=float(distance), store=store)
            for dish, distance, store in result.all()
        ]

    # SQLite fallback for in-memory test suites (no PostGIS available).
    stmt = (
        select(Dish, Store)
        .join(Store, Dish.store_id == Store.id)
        .where(and_(*conditions))
        .options(selectinload(Dish.store))
    )
    result = await db.execute(stmt)
    candidates: list[SafeDishCandidate] = []
    for dish, store in result.all():
        store_lat, store_lng = parse_point_wkt(store.location)
        dist = haversine_distance_meters(lat, lng, store_lat, store_lng)
        if dist <= max_distance_m:
            candidates.append(SafeDishCandidate(dish=dish, distance_meters=dist, store=store))
    candidates.sort(key=lambda item: item.distance_meters)
    return candidates[:limit]


async def list_candidate_dishes(
    db: AsyncSession,
    *,
    lat: float,
    lng: float,
    radius_km: float,
    excluded_allergens: list[str],
    limit: int,
    dietary_preference: DietaryPreference = DietaryPreference.NONE,
    current_time_vn: datetime | time | None = None,
) -> list[tuple[Dish, float, Store]]:
    """Backward-compatible wrapper around :func:`fetch_safe_candidates`.

    Kept for existing callers (e.g. ``RecommendationService``).  Allergen
    filtering is performed inside SQL by ``fetch_safe_candidates``.
    """
    candidates = await fetch_safe_candidates(
        db,
        lat=lat,
        lng=lng,
        radius_km=radius_km,
        current_time_vn=current_time_vn,
        excluded_allergens=excluded_allergens,
        dietary_preference=dietary_preference,
        limit=limit,
    )
    return [(c.dish, c.distance_meters, c.store) for c in candidates]


__all__ = [
    "SafeDishCandidate",
    "fetch_safe_candidates",
    "list_candidate_dishes",
]
