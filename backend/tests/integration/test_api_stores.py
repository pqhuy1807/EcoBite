"""Integration tests for Store Onboarding and Admin KYC verification endpoints."""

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


async def test_store_onboarding_success(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    """Đối tác cửa hàng (STORE_PARTNER) gửi hồ sơ đăng ký KYC thành công."""
    partner_token = await _register_and_login(
        client, "partner_kyc@ecobite.vn", "store_partner", db_session=db_session
    )

    payload = {
        "name": "Tiệm Bánh Mì Sài Gòn",
        "description": "Chuyên bánh mì tươi trong ngày",
        "address": "123 Nguyễn Huệ, Q.1, TP.HCM",
        "latitude": 10.776889,
        "longitude": 106.700806,
        "phone": "02838123456",
        "kyc_license_url": "https://cdn.ecobite.vn/kyc/license.pdf",
    }
    response = await client.post(
        "/api/v1/stores/onboard",
        json=payload,
        headers={"Authorization": f"Bearer {partner_token}"},
    )
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "Tiệm Bánh Mì Sài Gòn"
    assert data["kyc_status"] == "PENDING"
    assert "id" in data


async def test_consumer_cannot_onboard_store_returns_403(client: AsyncClient) -> None:
    """Tài khoản CONSUMER không được phép gọi API onboard cửa hàng (Guardrail #2)."""
    consumer_token = await _register_and_login(client, "consumer_kyc@ecobite.vn", "consumer")

    response = await client.post(
        "/api/v1/stores/onboard",
        json={"name": "Quán Test", "address": "123 Lê Lợi, Q.1"},
        headers={"Authorization": f"Bearer {consumer_token}"},
    )
    assert response.status_code == 403


async def test_admin_review_store_kyc(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    """Admin xem danh sách chờ duyệt và phê duyệt (APPROVED) hồ sơ quán."""
    partner_token = await _register_and_login(
        client, "partner_rev@ecobite.vn", "store_partner", db_session=db_session
    )
    admin_token = await _register_and_login(
        client, "admin_rev@ecobite.vn", "admin", db_session=db_session
    )

    onboard_resp = await client.post(
        "/api/v1/stores/onboard",
        json={
            "name": "Quán Cơm Tấm Bụi",
            "address": "45 Đinh Tiên Hoàng, Q.1, TP.HCM",
            "latitude": 10.788,
            "longitude": 106.698,
        },
        headers={"Authorization": f"Bearer {partner_token}"},
    )
    store_id = onboard_resp.json()["id"]

    # Admin lấy danh sách quán chờ duyệt
    pending_resp = await client.get(
        "/api/v1/admin/stores/pending",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert pending_resp.status_code == 200
    assert pending_resp.json()["total"] >= 1

    # Admin phê duyệt KYC
    review_resp = await client.patch(
        f"/api/v1/admin/stores/{store_id}/review",
        json={"decision": "APPROVED", "reject_reason": None},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert review_resp.status_code == 200
    assert review_resp.json()["kyc_status"] == "APPROVED"

    # Kiểm tra chi tiết quán sau khi duyệt
    detail_resp = await client.get(f"/api/v1/stores/{store_id}")
    assert detail_resp.status_code == 200
    assert detail_resp.json()["kyc_status"] == "APPROVED"


async def test_store_onboarding_without_optional_fields_succeeds(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    """Trường phone / kyc_license_url là tuỳ chọn (khớp nullability của model Store)."""
    partner_token = await _register_and_login(
        client, "partner_lite@ecobite.vn", "store_partner", db_session=db_session
    )

    response = await client.post(
        "/api/v1/stores/onboard",
        json={
            "name": "Quán Nghiêm Túc",
            "address": "9 Phạm Ngũ Lão, Q.1, TP.HCM",
            "latitude": 10.7701,
            "longitude": 106.6934,
        },
        headers={"Authorization": f"Bearer {partner_token}"},
    )
    assert response.status_code == 201
    assert response.json()["kyc_status"] == "PENDING"


async def test_partner_cannot_access_admin_pending_list(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    """Chỉ ADMIN được phép liệt kê các quán chờ duyệt KYC (Guardrail #2)."""
    partner_token = await _register_and_login(
        client, "partner_gate@ecobite.vn", "store_partner", db_session=db_session
    )

    response = await client.get(
        "/api/v1/admin/stores/pending",
        headers={"Authorization": f"Bearer {partner_token}"},
    )
    assert response.status_code == 403


async def test_admin_review_rejected_records_reason_and_excludes_pending(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    """Từ chối KYC qua schema chuẩn kyc_status/kyc_reject_reason: lưu lý do, rớt khỏi danh chờ."""
    partner_token = await _register_and_login(
        client, "partner_rej@ecobite.vn", "store_partner", db_session=db_session
    )
    admin_token = await _register_and_login(
        client, "admin_rej@ecobite.vn", "admin", db_session=db_session
    )

    onboard_resp = await client.post(
        "/api/v1/stores/onboard",
        json={
            "name": "Quán Ngừng Hoạt",
            "address": "1 Bến Chợ, Q.5, TP.HCM",
            "latitude": 10.7578,
            "longitude": 106.6664,
        },
        headers={"Authorization": f"Bearer {partner_token}"},
    )
    store_id = onboard_resp.json()["id"]

    review_resp = await client.patch(
        f"/api/v1/admin/stores/{store_id}/review",
        json={"kyc_status": "REJECTED", "kyc_reject_reason": "Giấy phép hết hiệu lực"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert review_resp.status_code == 200
    assert review_resp.json()["kyc_status"] == "REJECTED"
    assert review_resp.json()["reject_reason"] == "Giấy phép hết hiệu lực"

    pending = await client.get(
        "/api/v1/admin/stores/pending",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert all(item["id"] != store_id for item in pending.json()["items"])

    detail = await client.get(f"/api/v1/stores/{store_id}")
    assert detail.json()["kyc_reject_reason"] == "Giấy phép hết hiệu lực"


async def test_admin_review_requires_valid_decision(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    """Body thiếu decision/kyc_status hợp lệ phải trả về lỗi validate 422."""
    partner_token = await _register_and_login(
        client, "partner_bad_rev@ecobite.vn", "store_partner", db_session=db_session
    )
    admin_token = await _register_and_login(
        client, "admin_bad_rev@ecobite.vn", "admin", db_session=db_session
    )

    onboard_resp = await client.post(
        "/api/v1/stores/onboard",
        json={
            "name": "Quán Body Xấu",
            "address": "2 Bến Chợ, Q.5, TP.HCM",
            "latitude": 10.7580,
            "longitude": 106.6650,
        },
        headers={"Authorization": f"Bearer {partner_token}"},
    )
    store_id = onboard_resp.json()["id"]

    response = await client.patch(
        f"/api/v1/admin/stores/{store_id}/review",
        json={"decision": "MAYBE", "reject_reason": None},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert response.status_code == 422


async def test_admin_review_rejected_without_reason_returns_422(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    """R-08: Từ chối KYC (REJECTED) thiếu hoặc để trống reject_reason phải trả về 422."""
    partner_token = await _register_and_login(
        client, "partner_noreason@ecobite.vn", "store_partner", db_session=db_session
    )
    admin_token = await _register_and_login(
        client, "admin_noreason@ecobite.vn", "admin", db_session=db_session
    )

    onboard_resp = await client.post(
        "/api/v1/stores/onboard",
        json={
            "name": "Quán Thiếu Lý Do",
            "address": "3 Bến Chợ, Q.5, TP.HCM",
            "latitude": 10.7581,
            "longitude": 106.6651,
        },
        headers={"Authorization": f"Bearer {partner_token}"},
    )
    store_id = onboard_resp.json()["id"]

    invalid_payloads = [
        {"decision": "REJECTED"},
        {"decision": "REJECTED", "reject_reason": None},
        {"decision": "REJECTED", "reject_reason": "   "},
        {"kyc_status": "REJECTED", "kyc_reject_reason": ""},
    ]
    for payload in invalid_payloads:
        response = await client.patch(
            f"/api/v1/admin/stores/{store_id}/review",
            json=payload,
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert (
            response.status_code == 422
        ), f"Expected 422 for {payload}, got {response.status_code}"
        assert "Vui lòng cung cấp lý do từ chối hồ sơ KYC" in response.text


# ==============================================================================
# GET /api/v1/stores/me
# ==============================================================================


async def test_get_my_store_success_returns_store_profile(
    client: AsyncClient,
    store_partner: dict[str, object],
) -> None:
    """Authenticated store owner retrieves their own store profile (200 OK)."""
    response = await client.get(
        "/api/v1/stores/me",
        headers=store_partner["headers"],  # type: ignore[index]
    )
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "Test Store"
    assert data["kyc_status"] == "APPROVED"
    assert "id" in data
    assert "owner_id" in data
    assert "latitude" in data
    assert "longitude" in data


async def test_get_my_store_without_token_returns_401(client: AsyncClient) -> None:
    """Request without Bearer token returns 401 Unauthorized."""
    response = await client.get("/api/v1/stores/me")
    assert response.status_code == 401


async def test_get_my_store_consumer_returns_403(
    client: AsyncClient,
    consumer: dict[str, object],
) -> None:
    """Authenticated consumer (non-store role) cannot access /stores/me (403 Forbidden)."""
    response = await client.get(
        "/api/v1/stores/me",
        headers=consumer["headers"],  # type: ignore[index]
    )
    assert response.status_code == 403


async def test_get_my_store_partner_without_store_returns_404(
    client: AsyncClient,
    db_session,
) -> None:
    """Authenticated store partner with no onboarded store returns 404 Not Found."""
    user = User(
        email="partner_nostore@ecobite.vn",
        hashed_password="not-used",
        full_name="Partner No Store",
        role=UserRole.STORE_PARTNER,
    )
    db_session.add(user)
    await db_session.commit()

    headers = {"Authorization": f"Bearer {create_access_token(user.id)}"}
    response = await client.get(
        "/api/v1/stores/me",
        headers=headers,
    )
    assert response.status_code == 404
    assert "Không tìm thấy cửa hàng" in response.json()["detail"]
