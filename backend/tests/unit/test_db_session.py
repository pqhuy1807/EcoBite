"""Unit tests for app/db/session.py get_db lifecycle, rollback, and cleanup."""

from typing import Any
from unittest.mock import AsyncMock

import pytest

from app.db import session as db_session_module


class _FakeSession:
    def __init__(self) -> None:
        self.rollback = AsyncMock()
        self.entered = False
        self.exited_with: tuple[Any, Any, Any] | None = None

    async def __aenter__(self) -> "_FakeSession":
        self.entered = True
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> bool:
        self.exited_with = (exc_type, exc, tb)
        return False


async def test_get_db_yields_session_and_closes_cleanly(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_session = _FakeSession()
    monkeypatch.setattr(db_session_module, "AsyncSessionLocal", lambda: fake_session)

    gen = db_session_module.get_db()
    yielded = await anext(gen)

    assert yielded is fake_session
    assert fake_session.entered is True

    with pytest.raises(StopAsyncIteration):
        await anext(gen)

    fake_session.rollback.assert_not_awaited()
    assert fake_session.exited_with == (None, None, None)


async def test_get_db_rolls_back_and_closes_on_exception(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_session = _FakeSession()
    monkeypatch.setattr(db_session_module, "AsyncSessionLocal", lambda: fake_session)

    gen = db_session_module.get_db()
    yielded = await anext(gen)
    assert yielded is fake_session

    boom = RuntimeError("db failure during request")
    with pytest.raises(RuntimeError, match="db failure during request"):
        await gen.athrow(boom)

    fake_session.rollback.assert_awaited_once()
    assert fake_session.exited_with is not None
    assert fake_session.exited_with[0] is RuntimeError
    assert fake_session.exited_with[1] is boom
