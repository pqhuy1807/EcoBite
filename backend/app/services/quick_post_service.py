"""AI Feature 1 — Batch Quick-Post Multimodal Assistant & 2-Tier Allergen Guard.

Extracts structured surplus-dish drafts from Vietnamese voice clips or free-text
notes via Google Gemini 2.5 Flash Structured Output (`QuickPostExtractionResponse`),
grounded against the Store Partner's active Base Menu Catalog and authoritative
`Asia/Ho_Chi_Minh` server time (Guardrail #6).

The Gemini client is injected (optional) so the service can be unit-tested with
a fake client and degrades gracefully when the LLM is unavailable or returns
malformed output — the app never crashes because of Quick-Post.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from datetime import datetime, timedelta, timezone, tzinfo
from datetime import time as dt_time
from pathlib import Path
from typing import Any, Protocol, runtime_checkable
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import google.genai
from google.genai import types
from pydantic import BaseModel, ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.menu_item import MenuItem
from app.models.store import KycStatus
from app.repositories.menu_repo import list_by_store
from app.repositories.store_repo import get_store_by_owner_id
from app.schemas.nlp import (
    DetectionSource,
    NLPAllergenWarning,
    QuickPostExtractionResponse,
    SurplusDishItem,
)

logger = logging.getLogger(__name__)

# Exception Domain


class QuickPostInputError(ValueError):
    def __init__(self, message: str, *, status_code: int = 422):
        super().__init__(message)
        self.status_code = status_code


class QuickPostUnavailableError(RuntimeError):
    pass


class QuickPostStoreNotFoundError(LookupError):
    pass


class QuickPostStoreNotApprovedError(PermissionError):
    pass


@runtime_checkable
class GeminiQuickPostClient(Protocol):
    """Duck-typed Gemini client — only `generate_content` is required."""

    async def generate_content(
        self,
        *,
        model: str,
        contents: Any,
        config: Any,
    ) -> Any:  # pragma: no cover - protocol stub
        """Generate content and return an object with `.parsed` (Pydantic model)."""
        ...


def _sanitize_gemini_json_schema(node: Any) -> Any:
    """Strip JSON Schema keywords rejected by google-genai 1.3 `types.Schema` (e.g. gt/lt)."""
    if isinstance(node, dict):
        sanitized: dict[str, Any] = {}
        for key, value in node.items():
            if key == "exclusiveMinimum":
                if node.get("type") == "integer" and isinstance(value, int):
                    sanitized["minimum"] = value + 1
                continue
            if key == "exclusiveMaximum":
                if node.get("type") == "integer" and isinstance(value, int):
                    sanitized["maximum"] = value - 1
                continue
            sanitized[key] = _sanitize_gemini_json_schema(value)
        return sanitized
    if isinstance(node, list):
        return [_sanitize_gemini_json_schema(item) for item in node]
    return node


class GoogleGenAIQuickPostAdapter:
    """Async adapter wrapping google-genai with a bounded timeout."""

    def __init__(self, api_key: str, timeout_seconds: int | None = None) -> None:
        self._client = google.genai.Client(api_key=api_key)
        self._timeout_seconds = (
            timeout_seconds if timeout_seconds is not None else settings.GEMINI_TIMEOUT_SECONDS
        )

    async def generate_content(self, *, model: str, contents: Any, config: Any) -> Any:
        """Generate content asynchronously without blocking the FastAPI event loop."""
        effective_config = config
        if (
            isinstance(config, types.GenerateContentConfig)
            and isinstance(config.response_schema, type)
            and issubclass(config.response_schema, BaseModel)
        ):
            sanitized_schema = _sanitize_gemini_json_schema(
                config.response_schema.model_json_schema()
            )
            effective_config = config.model_copy(update={"response_schema": sanitized_schema})

        return await asyncio.wait_for(
            self._client.aio.models.generate_content(
                model=model,
                contents=contents,
                config=effective_config,
            ),
            timeout=self._timeout_seconds,
        )


MAX_PROMPT_MENU_ITEMS = 50
MAX_AUDIO_BYTES = 10 * 1024 * 1024  # 10 MB inline limit
AUDIO_MIME_ALIASES: dict[str, str] = {
    "audio/mp4": "audio/mp4",
    "audio/m4a": "audio/mp4",
    "audio/x-m4a": "audio/mp4",
    "audio/mpeg": "audio/mpeg",
    "audio/mp3": "audio/mpeg",
    "audio/wav": "audio/wav",
    "audio/x-wav": "audio/wav",
    "audio/webm": "audio/webm",
}
AUDIO_EXT_MIME_MAP: dict[str, str] = {
    ".m4a": "audio/mp4",
    ".mp3": "audio/mpeg",
    ".wav": "audio/wav",
    ".webm": "audio/webm",
}
VN_TZ: tzinfo
try:
    VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")
except ZoneInfoNotFoundError:
    VN_TZ = timezone(timedelta(hours=7))

QUICK_POST_SYSTEM_INSTRUCTION = """\
Bạn là trợ lý AI EcoBite chuyên bóc tách danh sách món ăn dư thừa cuối ca \
từ giọng nói hoặc văn bản tiếng Việt của chủ quán ăn/nhà hàng.

QUY TẮC BẮT BUỘC:
1. Menu Grounding: Đối chiếu món chủ quán nói với danh sách thực đơn gốc (JSON) được cung cấp.
   - Nếu khớp món trong thực đơn: gán đúng UUID vào `matched_menu_id`.
   - Nếu không có trong thực đơn: để `matched_menu_id = null`, TUYỆT ĐỐI KHÔNG tự bịa UUID.
2. Giá cả & tiếng lóng Việt Nam:
   - Quy đổi tiếng lóng (VD: "20 cành", "20k", "hai chục" -> 20000; "45k" -> 45000).
   - Nếu chủ quán KHÔNG nói giá gốc và món khớp thực đơn: để `original_price = null`.
   - Nếu chủ quán KHÔNG ấn định giá bán xả: để `override_discounted_price = null`.
3. Thời gian nhận món (`pickup_start`, `pickup_end`):
   - Trả về định dạng `HH:MM:SS` (24 giờ), quy đổi mốc tương đối ("từ giờ", "3h chiều",
     "8h30 tối") dựa trên giờ hiện tại `Asia/Ho_Chi_Minh` được cung cấp.
   - Đảm bảo `pickup_end` phải lớn hơn `pickup_start`.
4. Cảnh báo dị ứng 2 tầng theo 14 nhóm EU FIC:
   - `EXPLICIT`: chủ quán nhắc trực tiếp nguyên liệu gây dị ứng (VD: "đậu phộng rang", "trứng").
   - `INFERRED`: suy luận từ ẩm thực Việt hoặc `base_allergens`/`standard_ingredients` của
     thực đơn (VD: nước mắm -> Fish, chả trứng -> Eggs, bánh mì -> Gluten).
   - Ghi chú khẩu vị/kiêng kỵ địa phương (hành lá, mỡ hành, cay, chay...) vào `dietary_notes`.
5. Giữ nguyên TẤT CẢ các món chủ quán liệt kê, không tự ý lọc bỏ món nào.
"""


class QuickPostService:
    """AI Feature 1 service — Batch Quick-Post Multimodal Assistant."""

    def __init__(
        self,
        db: AsyncSession,
        *,
        gemini_client: GeminiQuickPostClient | None = None,
    ) -> None:
        self.db = db
        self.gemini_client = gemini_client

    async def parse_dish_nlp(
        self,
        *,
        owner_id: UUID,
        raw_text: str | None = None,
        audio_bytes: bytes | None = None,
        audio_mime_type: str | None = None,
        audio_filename: str | None = None,
        reference_time: datetime | None = None,
    ) -> QuickPostExtractionResponse:
        """Extract menu-grounded surplus dish drafts via Gemini Structured Output."""
        store = await get_store_by_owner_id(db=self.db, owner_id=owner_id)
        if store is None:
            raise QuickPostStoreNotFoundError(f"Store not found for owner_id: {owner_id}")

        if store.kyc_status != KycStatus.APPROVED:
            raise QuickPostStoreNotApprovedError(f"Store is not approved for owner_id: {owner_id}")

        clean_text = (raw_text or "").strip()
        if not clean_text and audio_bytes is None:
            raise QuickPostInputError(
                "Vui lòng cung cấp file ghi âm hoặc nội dung văn bản mô tả món ăn",
                status_code=422,
            )

        normalized_audio_mime: str | None = None
        if audio_bytes is not None:
            normalized_audio_mime = self._validate_and_normalize_audio(
                audio_bytes=audio_bytes,
                mime_type=audio_mime_type,
                filename=audio_filename,
            )

        if self.gemini_client is None:
            raise QuickPostUnavailableError(
                "Dịch vụ AI Quick-Post hiện tạm gián đoạn. "
                "Vui lòng thử lại sau hoặc nhập món thủ công."
            )

        # Micro-step 1: Menu Grounding (lấy full active catalog & cắt tối đa 50 món vào prompt)
        menu_list = await list_by_store(db=self.db, store_id=store.id, active_only=True)
        full_catalog_map: dict[UUID, MenuItem] = {item.id: item for item in menu_list}
        menu_items = menu_list[:MAX_PROMPT_MENU_ITEMS]

        payload = [
            {
                "id": str(item.id),
                "name": item.name,
                "description": item.description or "",
                "original_price": float(item.original_price),
                "dietary_type": str(item.dietary_type),
                "standard_ingredients": item.standard_ingredients or [],
                "base_allergens": item.base_allergens or [],
            }
            for item in menu_items
        ]
        catalog_json = json.dumps(payload, ensure_ascii=False)

        # Micro-step 2: Giờ chuẩn Asia/Ho_Chi_Minh làm mốc quy đổi giờ tương đối
        if reference_time is None:
            now_vn = datetime.now(VN_TZ)
        elif reference_time.tzinfo is None:
            now_vn = reference_time.replace(tzinfo=VN_TZ)
        else:
            now_vn = reference_time.astimezone(VN_TZ)
        current_time_str = now_vn.strftime("%H:%M:%S")

        # Micro-step 3: Dựng multimodal `contents` & `GenerateContentConfig`
        prompt_sections = [
            f"Giờ hiện tại của hệ thống (Asia/Ho_Chi_Minh): {current_time_str}",
            f"Thực đơn gốc đang hoạt động của quán (JSON):\n{catalog_json}",
        ]
        if clean_text:
            prompt_sections.append(f"Nội dung văn bản chủ quán nhập:\n{clean_text}")
        if audio_bytes is not None:
            prompt_sections.append(
                "Hãy lắng nghe file âm thanh tiếng Việt đính kèm và kết hợp với văn bản (nếu có) "
                "để bóc tách đầy đủ danh sách món ăn dư thừa."
            )

        contents: list[Any] = ["\n\n".join(prompt_sections)]
        if audio_bytes is not None and normalized_audio_mime is not None:
            contents.append(
                types.Part.from_bytes(
                    data=audio_bytes,
                    mime_type=normalized_audio_mime,
                )
            )

        config = types.GenerateContentConfig(
            system_instruction=QUICK_POST_SYSTEM_INSTRUCTION,
            response_mime_type="application/json",
            response_schema=QuickPostExtractionResponse,
            temperature=0.1,
        )

        # Micro-step 4: Gọi Gemini + bắt lỗi an toàn + ghi log vận hành
        if audio_bytes is not None and clean_text:
            input_mode = "audio+text"
        elif audio_bytes is not None:
            input_mode = "audio"
        else:
            input_mode = "text"

        started_at = time.perf_counter()
        try:
            response = await self.gemini_client.generate_content(
                model=settings.gemini_model,
                contents=contents,
                config=config,
            )
        except Exception as exc:
            latency_ms = round((time.perf_counter() - started_at) * 1000, 1)
            logger.warning(
                "Quick-Post Gemini call failed: store_id=%s input_mode=%s error=%s latency_ms=%.1f",
                store.id,
                input_mode,
                type(exc).__name__,
                latency_ms,
            )
            raise QuickPostUnavailableError(
                "Dịch vụ AI Quick-Post hiện tạm gián đoạn. "
                "Vui lòng thử lại sau hoặc nhập món thủ công."
            ) from exc

        extraction = self._parse_gemini_response(
            response=response,
            store_id=store.id,
            input_mode=input_mode,
            started_at=started_at,
        )

        latency_ms = round((time.perf_counter() - started_at) * 1000, 1)
        logger.info(
            "Quick-Post Gemini extracted: store_id=%s input_mode=%s items=%d latency_ms=%.1f",
            store.id,
            input_mode,
            len(extraction.items),
            latency_ms,
        )

        return self._post_validate_extraction(extraction, full_catalog_map)

    @staticmethod
    def _parse_gemini_response(
        *, response: Any, store_id: UUID, input_mode: str, started_at: float
    ) -> QuickPostExtractionResponse:
        try:
            parse = getattr(response, "parsed", None)
            if isinstance(parse, QuickPostExtractionResponse):
                return parse
            if parse is not None:
                return QuickPostExtractionResponse.model_validate(parse)

            text = getattr(response, "text", None)
            if not isinstance(text, str) or text.strip() == "":
                raise ValueError("Empty response from Gemini")
            else:
                return QuickPostExtractionResponse.model_validate_json(text)
        except (ValidationError, ValueError, TypeError) as exc:
            latency_ms = round((time.perf_counter() - started_at) * 1000, 1)
            logger.warning(
                "Quick-Post invalid Gemini payload: store_id=%s input_mode=%s "
                "error=%s latency_ms=%.1f",
                store_id,
                input_mode,
                type(exc).__name__,
                latency_ms,
            )
            raise QuickPostUnavailableError(
                "Dịch vụ AI Quick-Post hiện tạm gián đoạn. "
                "Vui lòng thử lại sau hoặc nhập món thủ công."
            ) from exc

    @staticmethod
    def _post_validate_extraction(
        extraction: QuickPostExtractionResponse, full_catalog_map: dict[UUID, MenuItem]
    ) -> QuickPostExtractionResponse:
        start = dt_time.fromisoformat(extraction.pickup_start)
        end = dt_time.fromisoformat(extraction.pickup_end)
        if end <= start:
            raise QuickPostUnavailableError(
                "Khung giờ nhận món AI bóc tách không hợp lệ. "
                "Vui lòng thử lại hoặc nhập món thủ công."
            )

        validated_items: list[SurplusDishItem] = []
        for item in extraction.items:
            warning = list(item.missing_fields_warning)
            matched_id = item.matched_menu_id
            original_price = item.original_price

            # Case 1 : Store has not had Menu
            if not full_catalog_map:
                matched_id = None
                warning.append("Store does not have Menu")

            # Case 2 : Store has Menu and matched_id has value
            elif matched_id is not None:
                catalog_item = full_catalog_map.get(matched_id)
                if not catalog_item:
                    matched_id = None
                    warning.append("Invalid UUID")
                else:
                    if original_price is None:
                        original_price = float(catalog_item.original_price)

            # Case 3 : Matched_id is None
            else:
                warning.append("Dish does not match the Store's Menu")

            deduped_allergens: dict[str, NLPAllergenWarning] = {}
            for allergen_warning in item.allergens:
                key = str(allergen_warning.allergen)

                existing = deduped_allergens.get(key)
                if existing is None or (
                    existing.source != DetectionSource.EXPLICIT
                    and allergen_warning.source == DetectionSource.EXPLICIT
                ):
                    deduped_allergens[key] = allergen_warning

            final_item = item.model_copy(
                update={
                    "matched_menu_id": matched_id,
                    "original_price": original_price,
                    "allergens": list(deduped_allergens.values()),
                    "missing_fields_warning": warning,
                }
            )
            validated_items.append(final_item)
        return extraction.model_copy(update={"items": validated_items})

    @staticmethod
    def _validate_and_normalize_audio(
        audio_bytes: bytes,
        mime_type: str | None,
        filename: str | None,
    ) -> str:
        """Validate inline audio byte size and normalize MIME type for Gemini."""
        if len(audio_bytes) == 0:
            raise QuickPostInputError(
                "File âm thanh không được rỗng (0 byte)",
                status_code=422,
            )
        if len(audio_bytes) > MAX_AUDIO_BYTES:
            raise QuickPostInputError(
                "File âm thanh vượt quá giới hạn tối đa 10 MB",
                status_code=413,
            )

        base_mime = (mime_type or "").partition(";")[0].strip().lower()
        normalized = AUDIO_MIME_ALIASES.get(base_mime)

        if normalized is None and base_mime in ("", "application/octet-stream") and filename:
            ext = Path(filename).suffix.lower()
            normalized = AUDIO_EXT_MIME_MAP.get(ext)

        if normalized is None:
            raise QuickPostInputError(
                "Định dạng âm thanh không được hỗ trợ. Chỉ chấp nhận: .m4a, .mp3, .wav, .webm",
                status_code=415,
            )
        return normalized


def build_quick_post_service(
    db: AsyncSession,
    gemini_client: GeminiQuickPostClient | None = None,
) -> QuickPostService:
    """Factory for ``QuickPostService`` — keeps endpoint layer dependency-free."""
    if gemini_client is not None:
        return QuickPostService(db, gemini_client=gemini_client)

    try:
        resolved_client: GeminiQuickPostClient | None = GoogleGenAIQuickPostAdapter(
            api_key=settings.gemini_key,
            timeout_seconds=settings.GEMINI_TIMEOUT_SECONDS,
        )
    except ValueError:
        logger.warning("Quick-Post: Gemini API key not configured — running in degraded mode")
        resolved_client = None
    return QuickPostService(db, gemini_client=resolved_client)
