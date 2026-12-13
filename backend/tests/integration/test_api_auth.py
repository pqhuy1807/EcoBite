"""Integration tests for /api/v1/auth endpoints (register + login + refresh)."""

REGISTER_URL = "/api/v1/auth/register"
LOGIN_URL = "/api/v1/auth/login"
REFRESH_URL = "/api/v1/auth/refresh"

USER_PAYLOAD: dict[str, str] = {
    "email": "consumer@ecobite.vn",
    "password": "S3curePass!2024",
    "full_name": "Nguyen Van A",
}

FORM_CREDENTIALS: dict[str, str] = {
    "username": USER_PAYLOAD["email"],
    "password": USER_PAYLOAD["password"],
}


async def test_register_user_success(client) -> None:
    response = await client.post(REGISTER_URL, json=USER_PAYLOAD)

    assert response.status_code == 201
    body = response.json()
    assert body["email"] == USER_PAYLOAD["email"]
    assert body["role"] == "consumer"
    # The hashed password must never leak through the API response.
    assert "password" not in body
    assert "hashed_password" not in body


async def test_register_duplicate_email_returns_409(client) -> None:
    await client.post(REGISTER_URL, json=USER_PAYLOAD)

    response = await client.post(REGISTER_URL, json=USER_PAYLOAD)

    assert response.status_code == 409
    assert response.json()["detail"] == "Email already registered"


async def test_register_short_password_returns_422(client) -> None:
    response = await client.post(
        REGISTER_URL, json={**USER_PAYLOAD, "email": "short@ecobite.vn", "password": "123"}
    )

    assert response.status_code == 422


async def test_login_success_returns_bearer_token(client) -> None:
    await client.post(REGISTER_URL, json=USER_PAYLOAD)

    response = await client.post(LOGIN_URL, data=FORM_CREDENTIALS)

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["refresh_token"]
    assert body["expires_in"] == 3600
    assert body["user"]["email"] == USER_PAYLOAD["email"]
    assert body["user"]["role"] == "CONSUMER"


async def test_login_with_json_payload_success(client) -> None:
    """Frontend React calls /auth/login with JSON body { email, password }."""
    await client.post(REGISTER_URL, json=USER_PAYLOAD)

    response = await client.post(
        LOGIN_URL,
        json={"email": USER_PAYLOAD["email"], "password": USER_PAYLOAD["password"]},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["refresh_token"]
    assert body["user"]["full_name"] == USER_PAYLOAD["full_name"]


async def test_login_refresh_token_flow(client) -> None:
    """Validate exchanging refresh token for a new valid access token."""
    await client.post(REGISTER_URL, json=USER_PAYLOAD)

    login_resp = await client.post(
        LOGIN_URL,
        json={"email": USER_PAYLOAD["email"], "password": USER_PAYLOAD["password"]},
    )
    refresh_token = login_resp.json()["refresh_token"]

    refresh_resp = await client.post(
        REFRESH_URL,
        json={"refresh_token": refresh_token},
    )
    assert refresh_resp.status_code == 200
    refreshed_body = refresh_resp.json()
    assert refreshed_body["access_token"]
    assert refreshed_body["user"]["email"] == USER_PAYLOAD["email"]


async def test_login_wrong_password_returns_401(client) -> None:
    await client.post(REGISTER_URL, json=USER_PAYLOAD)

    response = await client.post(
        LOGIN_URL, data={"username": FORM_CREDENTIALS["username"], "password": "TotallyWrong"}
    )

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


async def test_login_unknown_email_returns_401(client) -> None:
    response = await client.post(
        LOGIN_URL, data={"username": "ghost@ecobite.vn", "password": "S3curePass!2024"}
    )

    assert response.status_code == 401


async def test_login_inactive_user_returns_403_json_and_form(client, db_session) -> None:
    """[H5] Tài khoản is_active=False bị chặn 403 khi login (JSON/Form), sai mật khẩu 401."""
    from sqlalchemy import select

    from app.models.user import User

    reg = await client.post(REGISTER_URL, json=USER_PAYLOAD)
    assert reg.status_code == 201

    user = (
        await db_session.execute(select(User).where(User.email == USER_PAYLOAD["email"]))
    ).scalar_one()
    user.is_active = False
    await db_session.commit()

    json_resp = await client.post(
        LOGIN_URL,
        json={"email": USER_PAYLOAD["email"], "password": USER_PAYLOAD["password"]},
    )
    assert json_resp.status_code == 403
    assert json_resp.json()["detail"] == "Inactive user"

    form_resp = await client.post(LOGIN_URL, data=FORM_CREDENTIALS)
    assert form_resp.status_code == 403
    assert form_resp.json()["detail"] == "Inactive user"

    wrong_pw_resp = await client.post(
        LOGIN_URL,
        json={"email": USER_PAYLOAD["email"], "password": "WrongPassword123!"},
    )
    assert wrong_pw_resp.status_code == 401


async def test_login_invalid_json_returns_422(client) -> None:
    response = await client.post(
        LOGIN_URL,
        content=b"{not-valid-json",
        headers={"Content-Type": "application/json"},
    )

    assert response.status_code == 422
    assert response.json()["detail"] == "Invalid JSON payload"


async def test_login_missing_credentials_returns_422(client) -> None:
    response = await client.post(LOGIN_URL, json={"email": USER_PAYLOAD["email"]})

    assert response.status_code == 422
    assert response.json()["detail"] == "Missing email or password"


async def test_refresh_with_access_token_returns_401(client) -> None:
    await client.post(REGISTER_URL, json=USER_PAYLOAD)
    login_resp = await client.post(
        LOGIN_URL,
        json={"email": USER_PAYLOAD["email"], "password": USER_PAYLOAD["password"]},
    )
    access_token = login_resp.json()["access_token"]

    response = await client.post(REFRESH_URL, json={"refresh_token": access_token})

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid or expired refresh token"
    assert response.headers["www-authenticate"] == "Bearer"


async def test_refresh_with_invalid_subject_uuid_returns_401(client) -> None:
    from app.core.security import create_refresh_token

    bad_sub_token = create_refresh_token(subject="not-a-valid-uuid")
    response = await client.post(REFRESH_URL, json={"refresh_token": bad_sub_token})

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid or expired refresh token"


async def test_refresh_with_malformed_jwt_returns_401(client) -> None:
    response = await client.post(REFRESH_URL, json={"refresh_token": "invalid.jwt.token"})

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid or expired refresh token"


async def test_refresh_inactive_user_returns_401(client, db_session) -> None:
    from app.core.security import create_refresh_token
    from app.models.user import User, UserRole

    inactive = User(
        email="inactive-refresh@ecobite.vn",
        hashed_password="not-used-by-refresh",
        full_name="Inactive User",
        role=UserRole.CONSUMER,
        is_active=False,
    )
    db_session.add(inactive)
    await db_session.commit()
    await db_session.refresh(inactive)

    token = create_refresh_token(subject=inactive.id)
    response = await client.post(REFRESH_URL, json={"refresh_token": token})

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid or expired refresh token"
