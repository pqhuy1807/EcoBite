"""Unit tests for app/services/auth.py authentication and refresh token logic."""

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from jose import jwt

from app.core.config import settings
from app.core.security import create_access_token, create_refresh_token, hash_password
from app.models.user import UserRole
from app.services import auth as auth_service


def _fake_user(*, is_active: bool = True, password: str = "S3curePass!2024") -> SimpleNamespace:
    return SimpleNamespace(
        id=uuid4(),
        email="user@ecobite.vn",
        full_name="Test User",
        role=UserRole.CONSUMER,
        hashed_password=hash_password(password),
        green_points_balance=10,
        created_at=datetime(2026, 12, 1, tzinfo=UTC),
        is_active=is_active,
    )


async def test_authenticate_user_unknown_email_returns_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db = AsyncMock()
    monkeypatch.setattr(
        auth_service.user_service, "get_user_by_email", AsyncMock(return_value=None)
    )

    assert await auth_service.authenticate_user(db, "missing@ecobite.vn", "pass") is None


async def test_authenticate_user_wrong_password_returns_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db = AsyncMock()
    user = _fake_user(password="CorrectPass123!")
    monkeypatch.setattr(
        auth_service.user_service, "get_user_by_email", AsyncMock(return_value=user)
    )

    assert await auth_service.authenticate_user(db, user.email, "WrongPass123!") is None


async def test_authenticate_user_valid_returns_user(monkeypatch: pytest.MonkeyPatch) -> None:
    db = AsyncMock()
    user = _fake_user(password="CorrectPass123!")
    monkeypatch.setattr(
        auth_service.user_service, "get_user_by_email", AsyncMock(return_value=user)
    )

    result = await auth_service.authenticate_user(db, user.email, "CorrectPass123!")
    assert result is user


async def test_login_for_user_invalid_returns_none(monkeypatch: pytest.MonkeyPatch) -> None:
    db = AsyncMock()
    monkeypatch.setattr(
        auth_service.user_service, "get_user_by_email", AsyncMock(return_value=None)
    )

    assert await auth_service.login_for_user(db, "missing@ecobite.vn", "pass") is None


async def test_login_for_user_valid_returns_token(monkeypatch: pytest.MonkeyPatch) -> None:
    db = AsyncMock()
    user = _fake_user(password="CorrectPass123!")
    monkeypatch.setattr(
        auth_service.user_service, "get_user_by_email", AsyncMock(return_value=user)
    )

    token = await auth_service.login_for_user(db, user.email, "CorrectPass123!")
    assert token is not None
    assert token.token_type == "bearer"
    assert token.access_token
    assert token.refresh_token
    assert token.user.id == str(user.id)
    assert token.user.role == "CONSUMER"


async def test_refresh_user_token_rejects_access_token_type() -> None:
    db = AsyncMock()
    access_token = create_access_token(subject=uuid4())

    assert await auth_service.refresh_user_token(db, access_token) is None


async def test_refresh_user_token_rejects_missing_subject() -> None:
    db = AsyncMock()
    token_without_sub = jwt.encode(
        {"type": "refresh"},
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM,
    )

    assert await auth_service.refresh_user_token(db, token_without_sub) is None


async def test_refresh_user_token_rejects_invalid_jwt() -> None:
    db = AsyncMock()

    assert await auth_service.refresh_user_token(db, "not.a.jwt") is None


async def test_refresh_user_token_rejects_non_uuid_subject() -> None:
    db = AsyncMock()
    token = create_refresh_token(subject="not-a-uuid")

    assert await auth_service.refresh_user_token(db, token) is None


async def test_refresh_user_token_rejects_missing_user(monkeypatch: pytest.MonkeyPatch) -> None:
    db = AsyncMock()
    monkeypatch.setattr(auth_service.user_service, "get_user_by_id", AsyncMock(return_value=None))
    token = create_refresh_token(subject=uuid4())

    assert await auth_service.refresh_user_token(db, token) is None


async def test_refresh_user_token_rejects_inactive_user(monkeypatch: pytest.MonkeyPatch) -> None:
    db = AsyncMock()
    inactive = _fake_user(is_active=False)
    monkeypatch.setattr(
        auth_service.user_service, "get_user_by_id", AsyncMock(return_value=inactive)
    )
    token = create_refresh_token(subject=inactive.id)

    assert await auth_service.refresh_user_token(db, token) is None


async def test_refresh_user_token_valid_returns_new_pair(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db = AsyncMock()
    user = _fake_user(is_active=True)
    monkeypatch.setattr(auth_service.user_service, "get_user_by_id", AsyncMock(return_value=user))
    token = create_refresh_token(subject=user.id)

    refreshed = await auth_service.refresh_user_token(db, token)
    assert refreshed is not None
    assert refreshed.access_token
    assert refreshed.refresh_token
    assert refreshed.user.email == user.email
