"""Unit tests for app/api/v1/endpoints/auth.py error and validation branches."""

from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi import HTTPException
from starlette.requests import Request

from app.api.v1.endpoints import auth as auth_endpoint
from app.schemas.token import RefreshTokenRequest, Token, UserLoginData
from app.schemas.user import UserCreate


def _make_request(*, content_type: str, body: bytes = b"") -> Request:
    async def receive() -> dict[str, object]:
        return {"type": "http.request", "body": body, "more_body": False}

    scope = {
        "type": "http",
        "method": "POST",
        "path": "/api/v1/auth/login",
        "headers": [(b"content-type", content_type.encode("latin-1"))],
    }
    return Request(scope, receive)


async def test_register_duplicate_email_raises_409(monkeypatch: pytest.MonkeyPatch) -> None:
    db = AsyncMock()
    monkeypatch.setattr(
        auth_endpoint.user_service,
        "get_user_by_email",
        AsyncMock(return_value=SimpleNamespace(id=uuid4())),
    )

    with pytest.raises(HTTPException) as exc_info:
        await auth_endpoint.register(
            UserCreate(email="dup@ecobite.vn", password="Password123!", full_name="Dup User"),
            db,
        )

    assert exc_info.value.status_code == 409
    assert exc_info.value.detail == "Email already registered"


async def test_login_invalid_json_raises_422() -> None:
    db = AsyncMock()
    request = _make_request(content_type="application/json", body=b"{bad-json")

    with pytest.raises(HTTPException) as exc_info:
        await auth_endpoint.login(request, db)

    assert exc_info.value.status_code == 422
    assert exc_info.value.detail == "Invalid JSON payload"


async def test_login_missing_credentials_raises_422() -> None:
    db = AsyncMock()
    request = _make_request(
        content_type="application/json",
        body=b'{"email": "only-email@ecobite.vn"}',
    )

    with pytest.raises(HTTPException) as exc_info:
        await auth_endpoint.login(request, db)

    assert exc_info.value.status_code == 422
    assert exc_info.value.detail == "Missing email or password"


async def test_login_invalid_credentials_raises_401(monkeypatch: pytest.MonkeyPatch) -> None:
    db = AsyncMock()
    request = _make_request(
        content_type="application/json",
        body=b'{"email": "user@ecobite.vn", "password": "wrong"}',
    )
    monkeypatch.setattr(
        auth_endpoint.auth_service,
        "login_for_user",
        AsyncMock(return_value=None),
    )

    with pytest.raises(HTTPException) as exc_info:
        await auth_endpoint.login(request, db)

    assert exc_info.value.status_code == 401
    assert exc_info.value.detail == "Incorrect email or password"
    assert exc_info.value.headers == {"WWW-Authenticate": "Bearer"}


async def test_refresh_token_invalid_raises_401(monkeypatch: pytest.MonkeyPatch) -> None:
    db = AsyncMock()
    monkeypatch.setattr(
        auth_endpoint.auth_service,
        "refresh_user_token",
        AsyncMock(return_value=None),
    )

    with pytest.raises(HTTPException) as exc_info:
        await auth_endpoint.refresh_token(RefreshTokenRequest(refresh_token="bad-token"), db)

    assert exc_info.value.status_code == 401
    assert exc_info.value.detail == "Invalid or expired refresh token"
    assert exc_info.value.headers == {"WWW-Authenticate": "Bearer"}


async def test_refresh_token_valid_returns_token(monkeypatch: pytest.MonkeyPatch) -> None:
    db = AsyncMock()
    expected = Token(
        access_token="acc",
        refresh_token="ref",
        token_type="bearer",
        expires_in=3600,
        user=UserLoginData(
            id=str(uuid4()),
            email="u@ecobite.vn",
            full_name="User",
            role="CONSUMER",
            green_points_balance=0,
            created_at=None,
        ),
    )
    monkeypatch.setattr(
        auth_endpoint.auth_service,
        "refresh_user_token",
        AsyncMock(return_value=expected),
    )

    result = await auth_endpoint.refresh_token(RefreshTokenRequest(refresh_token="good-token"), db)
    assert result == expected
