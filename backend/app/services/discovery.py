"""Spatial Discovery Service (PostGIS ST_DWithin / Haversine Radar Search)."""

from datetime import datetime
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.time import VIETNAM_TZ, now_vietnam, to_vietnam_datetime
from app.models.dish import DishStatus
from app.models.menu_item import ItemCategory
from app.models.store import KycStatus
from app.repositories import store_repo
from app.services.dish_service import DishService

MIN_RADIUS_KM = 1.0
MAX_RADIUS_KM = 10.0


class DiscoveryService:
    """Động cơ Không gian PostGIS Radar Discovery tối ưu SLA <= 100ms."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def search_nearby_stores(
        self,
        lat: float,
        lng: float,
        radius_km: float = 3.0,
        category: str | None = None,
        *,
        now: datetime | None = None,
    ) -> dict[str, Any]:
        """Truy vấn các cửa hàng trong bán kính chỉ định và trả về món đang mở bán."""
        if not (MIN_RADIUS_KM <= radius_km <= MAX_RADIUS_KM):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"radius_km phải nằm trong biên {MIN_RADIUS_KM:.0f}-{MAX_RADIUS_KM:.0f} km",
            )

        category_upper = category.upper() if category else None
        if category_upper is not None and category_upper not in ItemCategory.__members__:
            valid_categories = " / ".join(c.value for c in ItemCategory)
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"category phải thuộc 6 danh mục chuẩn: {valid_categories}",
            )

        if now is None:
            now_vn = now_vietnam()
        elif now.tzinfo is None:
            now_vn = now.replace(tzinfo=VIETNAM_TZ)
        else:
            now_vn = to_vietnam_datetime(now)

        nearby_stores = await store_repo.list_nearby_stores(
            self.db,
            lat=lat,
            lng=lng,
            radius_km=radius_km,
        )

        results: list[dict[str, Any]] = []
        for store, dist_m in nearby_stores:
            if store.kyc_status != KycStatus.APPROVED:
                continue
            store_lat, store_lng = store_repo.parse_point_wkt(store.location)

            active_dishes: list[dict[str, Any]] = []
            for d in store.dishes:
                if d.status != DishStatus.ACTIVE or d.remaining_quantity <= 0:
                    continue
                if (
                    d.created_at is not None
                    and to_vietnam_datetime(d.created_at).date() < now_vn.date()
                ):
                    continue
                if d.pickup_end_time < now_vn.time():
                    continue
                if category_upper and d.category.value != category_upper:
                    continue

                override_val = (
                    float(d.override_discounted_price)
                    if d.override_discounted_price is not None
                    else None
                )
                curr_price, rule_price, is_rule_active = (
                    DishService.calculate_time_shifted_discount(
                        original_price=float(d.original_price),
                        pickup_start_time=d.pickup_start_time,
                        pickup_end_time=d.pickup_end_time,
                        override_discounted_price=override_val,
                        current_time=now_vn,
                        rule_discount_start_time=d.rule_discount_start_time,
                    )
                )
                active_dishes.append(
                    {
                        "id": str(d.id),
                        "name": d.name,
                        "category": d.category.value,
                        "image_url": d.image_url,
                        "original_price": float(d.original_price),
                        "current_price": curr_price,
                        "rule_discount_price": (
                            float(d.rule_discount_price)
                            if d.rule_discount_price is not None
                            else rule_price
                        ),
                        "is_rule_discount_active": is_rule_active,
                        "pickup_window": (
                            f"{d.pickup_start_time.strftime('%H:%M')} - "
                            f"{d.pickup_end_time.strftime('%H:%M')}"
                        ),
                        "remaining_quantity": d.remaining_quantity,
                        "allergens": list(d.allergens or []),
                        "dietary_notes": list(d.dietary_notes or []),
                    }
                )

            if category_upper and not active_dishes:
                continue

            results.append(
                {
                    "id": str(store.id),
                    "name": store.name,
                    "address": store.address,
                    "latitude": store_lat,
                    "longitude": store_lng,
                    "distance_meters": dist_m,
                    "rating_avg": float(store.rating_avg),
                    "total_co2_saved_kg": float(store.total_co2_saved_kg),
                    "dishes": active_dishes,
                }
            )

        results.sort(key=lambda item: float(item["distance_meters"]))

        return {
            "total": len(results),
            "radius_km": radius_km,
            "user_location": {
                "lat": lat,
                "lng": lng,
            },
            "results": results,
        }
