"""Unit tests for app/api/v1/endpoints/ml.py exception-to-HTTP mappings."""

from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi import HTTPException

from app.api.v1.endpoints import ml as ml_endpoint
from app.models.user import UserRole
from app.schemas.nlp import QuickPostExtractionResponse, SurplusDishItem
from app.services.quick_post_service import (
    MAX_AUDIO_BYTES,
    QuickPostInputError,
    QuickPostStoreNotApprovedError,
    QuickPostStoreNotFoundError,
    QuickPostUnavailableError,
)


def _partner_user() -> SimpleNamespace:
    return SimpleNamespace(id=uuid4(), role=UserRole.STORE_PARTNER)


class _FakeUploadFile:
    def __init__(self, *, content: bytes, content_type: str, filename: str) -> None:
        self._content = content
        self.content_type = content_type
        self.filename = filename
        self.read_limit: int | None = None

    async def read(self, size: int = -1) -> bytes:
        self.read_limit = size
        return self._content


class _RaisingService:
    def __init__(self, exc: Exception) -> None:
        self._exc = exc

    async def parse_dish_nlp(self, **kwargs: object) -> QuickPostExtractionResponse:
        raise self._exc


class _SuccessService:
    def __init__(self, response: QuickPostExtractionResponse) -> None:
        self._response = response
        self.calls: list[dict[str, object]] = []

    async def parse_dish_nlp(self, **kwargs: object) -> QuickPostExtractionResponse:
        self.calls.append(kwargs)
        return self._response


@pytest.mark.parametrize(
    ("exc", "expected_status", "expected_detail"),
    [
        (
            QuickPostStoreNotFoundError("no store"),
            404,
            "Không tìm thấy cửa hàng thuộc tài khoản đối tác này",
        ),
        (
            QuickPostStoreNotApprovedError("pending kyc"),
            403,
            "Cửa hàng chưa được duyệt chứng nhận ATVSTP (KYC) để sử dụng Quick-Post",
        ),
        (
            QuickPostInputError("Audio too large", status_code=413),
            413,
            "Audio too large",
        ),
        (
            QuickPostInputError("Unsupported audio format", status_code=415),
            415,
            "Unsupported audio format",
        ),
        (
            QuickPostInputError("Missing audio or text", status_code=422),
            422,
            "Missing audio or text",
        ),
        (
            QuickPostUnavailableError("Gemini unavailable"),
            503,
            "Gemini unavailable",
        ),
    ],
)
async def test_parse_dish_nlp_exception_to_http_mapping(
    exc: Exception,
    expected_status: int,
    expected_detail: str,
) -> None:
    service = _RaisingService(exc)

    with pytest.raises(HTTPException) as exc_info:
        await ml_endpoint.parse_dish_nlp(
            current_user=_partner_user(),  # type: ignore[arg-type]
            service=service,  # type: ignore[arg-type]
            raw_text="Còn 5 cơm tấm",
        )

    assert exc_info.value.status_code == expected_status
    assert exc_info.value.detail == expected_detail


async def test_parse_dish_nlp_reads_audio_and_returns_response() -> None:
    expected = QuickPostExtractionResponse(
        pickup_start="18:00:00",
        pickup_end="20:00:00",
        items=[
            SurplusDishItem(
                dish_name="Cơm tấm",
                quantity=2,
            )
        ],
    )
    service = _SuccessService(expected)
    upload = _FakeUploadFile(
        content=b"audio-bytes",
        content_type="audio/webm",
        filename="voice.webm",
    )

    result = await ml_endpoint.parse_dish_nlp(
        current_user=_partner_user(),  # type: ignore[arg-type]
        service=service,  # type: ignore[arg-type]
        audio_file=upload,  # type: ignore[arg-type]
        raw_text=None,
    )

    assert result == expected
    assert upload.read_limit == MAX_AUDIO_BYTES + 1
    assert service.calls[0]["audio_bytes"] == b"audio-bytes"
    assert service.calls[0]["audio_mime_type"] == "audio/webm"
    assert service.calls[0]["audio_filename"] == "voice.webm"


def test_get_quick_post_service_delegates_to_builder(monkeypatch: pytest.MonkeyPatch) -> None:
    sentinel = object()
    db = AsyncMock()
    monkeypatch.setattr(ml_endpoint, "build_quick_post_service", lambda session: sentinel)

    assert ml_endpoint.get_quick_post_service(db) is sentinel
