"""Integration tests for PostGIS / Spatial Radar Discovery (/api/v1/stores/nearby)."""

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token
from app.models.user import User, UserRole

REGISTER_URL = "/api/v1/auth/register"
LOGIN_URL = "/api/v1/auth/login"


async def _register_and_login(
    client: AsyncClient,
    email: str,
    role: str,
    db_session: AsyncSession | None = None,
) -> str:
    if role.lower() == "consumer":
        password = "StrongPassword123!"
        await client.post(
            REGISTER_URL,
            json={
                "email": email,
                "password": password,
                "full_name": f"User {role}",
            },
        )
        resp = await client.post(
            LOGIN_URL,
            data={"username": email, "password": password},
        )
        return str(resp.json()["access_token"])

    assert db_session is not None, "db_session required for privileged test accounts"
    role_enum = UserRole(role.lower())
    user = User(
        email=email,
        hashed_password="not-used-by-token",
        full_name=f"User {role}",
        role=role_enum,
        is_active=True,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return create_access_token(user.id)


async def _setup_approved_store_with_dish(
    client: AsyncClient,
    partner_token: str,
    admin_token: str,
    *,
    name: str,
    lat: float,
    lng: float,
    dish_name: str,
    category: str,
) -> str:
    onboard = await client.post(
        "/api/v1/stores/onboard",
        json={
            "name": name,
            "address": "TP.HCM",
            "latitude": lat,
            "longitude": lng,
        },
        headers={"Authorization": f"Bearer {partner_token}"},
    )
    store_id = str(onboard.json()["id"])

    await client.patch(
        f"/api/v1/admin/stores/{store_id}/review",
        json={"decision": "APPROVED"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )

    menu_resp = await client.post(
        f"/api/v1/stores/{store_id}/menu-items",
        json={
            "name": dish_name,
            "category": category,
            "original_price": 45000.0,
            "image_url": "https://cdn.ecobite.vn/menu/sample.jpg",
        },
        headers={"Authorization": f"Bearer {partner_token}"},
    )
    menu_item_id = menu_resp.json()["id"]

    dish_resp = await client.post(
        "/api/v1/dishes",
        json={
            "menu_item_id": menu_item_id,
            "pickup_start_time": "00:00:00",
            "pickup_end_time": "23:59:59",
            "total_quantity": 5,
        },
        headers={"Authorization": f"Bearer {partner_token}"},
    )
    return {"store_id": store_id, "dish_id": str(dish_resp.json()["id"])}


async def test_discovery_nearby_stores_success(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    """Tìm kiếm quán lân cận bằng tọa độ GPS trong bán kính 3km."""
    partner_token = await _register_and_login(
        client, "partner_disc@ecobite.vn", "store_partner", db_session=db_session
    )
    admin_token = await _register_and_login(
        client, "admin_disc@ecobite.vn", "admin", db_session=db_session
    )

    # Quán 1: Cách tâm Nguyễn Huệ ~200m (Trong bán kính 3km)
    await _setup_approved_store_with_dish(
        client,
        partner_token,
        admin_token,
        name="Cơm Tấm Nguyễn Huệ",
        lat=10.7755,
        lng=106.7015,
        dish_name="Cơm sườn bì chả",
        category="RICE",
    )

    # Quán 2: Ở Thủ Đức cách ~15km (Ngoài bán kính 3km)
    await _setup_approved_store_with_dish(
        client,
        partner_token,
        admin_token,
        name="Bún Bò Làng Đại Học",
        lat=10.8750,
        lng=106.8000,
        dish_name="Bún bò Huế",
        category="NOODLES",
    )

    response = await client.get(
        "/api/v1/stores/nearby",
        params={"lat": 10.7769, "lng": 106.7009, "radius_km": 3.0},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1
    assert data["results"][0]["name"] == "Cơm Tấm Nguyễn Huệ"
    assert data["results"][0]["distance_meters"] < 3000


async def test_discovery_nearby_stores_with_category_filter(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    """Tìm kiếm quán lân cận kết hợp bộ lọc danh mục ẩm thực (RICE vs BAKERY)."""
    partner_token = await _register_and_login(
        client, "partner_cat@ecobite.vn", "store_partner", db_session=db_session
    )
    admin_token = await _register_and_login(
        client, "admin_cat@ecobite.vn", "admin", db_session=db_session
    )

    await _setup_approved_store_with_dish(
        client,
        partner_token,
        admin_token,
        name="Tiệm Bánh Ngọt Bến Nghé",
        lat=10.7768,
        lng=106.7008,
        dish_name="Bánh Croissant Bơ Pháp",
        category="BAKERY",
    )

    resp_bakery = await client.get(
        "/api/v1/stores/nearby",
        params={"lat": 10.7769, "lng": 106.7009, "radius_km": 3.0, "category": "BAKERY"},
    )
    assert resp_bakery.status_code == 200
    assert resp_bakery.json()["total"] == 1

    resp_rice = await client.get(
        "/api/v1/stores/nearby",
        params={"lat": 10.7769, "lng": 106.7009, "radius_km": 3.0, "category": "RICE"},
    )
    assert resp_rice.status_code == 200
    assert resp_rice.json()["total"] == 0


async def test_discovery_nearby_rejects_radius_out_of_bounds(client: AsyncClient) -> None:
    """Bán kính radar nằm trong biên 1-10km: dưới 1km hoặc trên 10km lỗi 422."""
    for radius in (0.5, 10.5):
        response = await client.get(
            "/api/v1/stores/nearby",
            params={"lat": 10.7769, "lng": 106.7009, "radius_km": radius},
        )
        assert response.status_code == 422


async def test_discovery_nearby_rejects_unknown_category(client: AsyncClient) -> None:
    """Category ngoài 6 danh mục chuẩn phải báo lỗi validate 422."""
    response = await client.get(
        "/api/v1/stores/nearby",
        params={"lat": 10.7769, "lng": 106.7009, "category": "DIET"},
    )
    assert response.status_code == 422


async def test_discovery_nearby_excludes_sold_out_dish(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    """Quán hết số suất dư thừa (SOLD_OUT) phải trả về với danh sách dishes rỗng."""
    partner_token = await _register_and_login(
        client, "partner_soldout@ecobite.vn", "store_partner", db_session=db_session
    )
    admin_token = await _register_and_login(
        client, "admin_soldout@ecobite.vn", "admin", db_session=db_session
    )

    setup = await _setup_approved_store_with_dish(
        client,
        partner_token,
        admin_token,
        name="Gánh Bánh Nguyễn Thông",
        lat=10.7768,
        lng=106.7008,
        dish_name="Bánh tiêu xả ca",
        category="BAKERY",
    )

    # Xả sạch tồn kho ca: đặt remaining_quantity = 0 -> chuyển trạng thái SOLD_OUT
    response = await client.patch(
        f"/api/v1/dishes/{setup['dish_id']}/quantity",
        json={"quantity": 0},
        headers={"Authorization": f"Bearer {partner_token}"},
    )
    assert response.status_code == 200

    nearby = await client.get(
        "/api/v1/stores/nearby",
        params={"lat": 10.7769, "lng": 106.7009, "radius_km": 3.0},
    )
    assert nearby.status_code == 200
    data = nearby.json()
    # Quán vẫn hiển thị trong bản đồ nhưng không còn suất ăn nào để mở bán
    assert data["total"] == 1
    assert data["results"][0]["dishes"] == []


async def test_discovery_nearby_excludes_pending_and_rejected_stores(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    """Radar công khai chỉ trả về quán đã APPROVED KYC, loại bỏ PENDING và REJECTED."""
    partner_token = await _register_and_login(
        client, "partner_pending_radar@ecobite.vn", "store_partner", db_session=db_session
    )
    admin_token = await _register_and_login(
        client, "admin_pending_radar@ecobite.vn", "admin", db_session=db_session
    )

    pending_resp = await client.post(
        "/api/v1/stores/onboard",
        json={
            "name": "Quán Chờ Duyệt Radar",
            "address": "123 Nguyễn Huệ, Q.1",
            "latitude": 10.7768,
            "longitude": 106.7008,
        },
        headers={"Authorization": f"Bearer {partner_token}"},
    )
    assert pending_resp.status_code == 201

    rejected_resp = await client.post(
        "/api/v1/stores/onboard",
        json={
            "name": "Quán Bị Từ Chối Radar",
            "address": "124 Nguyễn Huệ, Q.1",
            "latitude": 10.7768,
            "longitude": 106.7008,
        },
        headers={"Authorization": f"Bearer {partner_token}"},
    )
    assert rejected_resp.status_code == 201
    rej_id = rejected_resp.json()["id"]
    await client.patch(
        f"/api/v1/admin/stores/{rej_id}/review",
        json={"decision": "REJECTED", "reject_reason": "Thiếu giấy phép"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )

    nearby = await client.get(
        "/api/v1/stores/nearby",
        params={"lat": 10.7769, "lng": 106.7009, "radius_km": 3.0},
    )
    assert nearby.status_code == 200
    assert nearby.json()["total"] == 0
