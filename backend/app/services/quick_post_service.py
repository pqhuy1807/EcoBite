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
import re
import time
import unicodedata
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

from app.core.allergens import fold_vietnamese, normalize_allergens
from app.core.config import settings
from app.models.menu_item import MenuItem
from app.models.store import KycStatus
from app.repositories.menu_repo import list_by_store
from app.repositories.store_repo import get_store_by_owner_id
from app.schemas.nlp import (
    AllergenRiskLevel,
    DetectionSource,
    EUAllergen,
    EvidenceVerificationStatus,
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


_BACKEND_ONLY_SCHEMA_FIELDS = frozenset({"verification_status"})
_BACKEND_ONLY_SCHEMA_DEFS = frozenset({"EvidenceVerificationStatus"})
_COMPACT_STRIP_KEYS = frozenset({"description", "title"})


def _sanitize_gemini_json_schema(node: Any, *, compact: bool = True) -> Any:
    """Sanitize Pydantic JSON Schema for ``google-genai==1.3.0`` and optionally compact it.

    - Flattens single-item ``allOf: [{"$ref": ...}]`` emitted by Pydantic v2 for enums with
      defaults/descriptions (which otherwise crashes ``google-genai==1.3.0`` ``t_schema``
      with ``AttributeError: 'NoneType' object has no attribute 'upper'``).
    - Converts integer ``exclusiveMinimum``/``exclusiveMaximum`` to ``minimum``/``maximum``.
    - Removes backend-only fields (``verification_status``) and unused ``$defs``.
    - When ``compact=True``, strips verbose ``description`` and ``title`` metadata to reduce
      prompt token count and P95 latency while preserving all types, enums, and required fields.
    """
    if isinstance(node, dict):
        # Flatten single-element allOf wrappers before recursing so google-genai sees $ref/type
        working = dict(node)
        all_of = working.get("allOf")
        if isinstance(all_of, list) and len(all_of) == 1 and isinstance(all_of[0], dict):
            working.pop("allOf")
            for inner_key, inner_val in all_of[0].items():
                working.setdefault(inner_key, inner_val)

        sanitized: dict[str, Any] = {}
        for key, value in working.items():
            if compact and key in _COMPACT_STRIP_KEYS:
                continue
            if key == "exclusiveMinimum":
                if working.get("type") == "integer" and isinstance(value, int):
                    sanitized["minimum"] = value + 1
                continue
            if key == "exclusiveMaximum":
                if working.get("type") == "integer" and isinstance(value, int):
                    sanitized["maximum"] = value - 1
                continue
            if key == "$defs" and isinstance(value, dict):
                sanitized[key] = {
                    def_name: _sanitize_gemini_json_schema(def_val, compact=compact)
                    for def_name, def_val in value.items()
                    if def_name not in _BACKEND_ONLY_SCHEMA_DEFS
                }
                continue
            if key == "properties" and isinstance(value, dict):
                sanitized[key] = {
                    prop_name: _sanitize_gemini_json_schema(prop_val, compact=compact)
                    for prop_name, prop_val in value.items()
                    if prop_name not in _BACKEND_ONLY_SCHEMA_FIELDS
                }
                continue
            if key == "required" and isinstance(value, list):
                sanitized[key] = [req for req in value if req not in _BACKEND_ONLY_SCHEMA_FIELDS]
                continue
            sanitized[key] = _sanitize_gemini_json_schema(value, compact=compact)
        return sanitized
    if isinstance(node, list):
        return [_sanitize_gemini_json_schema(item, compact=compact) for item in node]
    return node


def _apply_thinking_budget(
    config: types.GenerateContentConfig,
    thinking_budget: int | None,
) -> types.GenerateContentConfig:
    """Attach ``ThinkingConfig(thinking_budget=...)`` when supported by the installed SDK."""
    if thinking_budget is None:
        return config
    thinking_cfg_cls = getattr(types, "ThinkingConfig", None)
    if thinking_cfg_cls is None:
        return config
    try:
        thinking_cfg = thinking_cfg_cls(thinking_budget=thinking_budget)
        return config.model_copy(update={"thinking_config": thinking_cfg})
    except (TypeError, ValueError, ValidationError) as exc:
        logger.debug("Quick-Post ThinkingConfig unsupported by SDK: %s", type(exc).__name__)
        return config


class GoogleGenAIQuickPostAdapter:
    """Async adapter wrapping google-genai with bounded timeout and optional thinking budget."""

    def __init__(
        self,
        api_key: str,
        timeout_seconds: int | None = None,
        *,
        thinking_budget: int | None = None,
        compact_schema: bool = True,
    ) -> None:
        self._client = google.genai.Client(api_key=api_key)
        self._timeout_seconds = (
            timeout_seconds if timeout_seconds is not None else settings.GEMINI_TIMEOUT_SECONDS
        )
        self._thinking_budget = thinking_budget
        self._compact_schema = compact_schema

    async def generate_content(self, *, model: str, contents: Any, config: Any) -> Any:
        """Generate content asynchronously without blocking the FastAPI event loop."""
        effective_config = config
        if (
            isinstance(config, types.GenerateContentConfig)
            and isinstance(config.response_schema, type)
            and issubclass(config.response_schema, BaseModel)
        ):
            sanitized_schema = _sanitize_gemini_json_schema(
                config.response_schema.model_json_schema(),
                compact=self._compact_schema,
            )
            effective_config = config.model_copy(update={"response_schema": sanitized_schema})

        config_with_thinking = (
            _apply_thinking_budget(effective_config, self._thinking_budget)
            if isinstance(effective_config, types.GenerateContentConfig)
            else effective_config
        )

        try:
            return await asyncio.wait_for(
                self._client.aio.models.generate_content(
                    model=model,
                    contents=contents,
                    config=config_with_thinking,
                ),
                timeout=self._timeout_seconds,
            )
        except Exception as exc:
            if config_with_thinking is not effective_config and "thinking" in str(exc).lower():
                logger.info(
                    "Model %s rejected thinking_config; retrying without thinking_budget",
                    model,
                )
                return await asyncio.wait_for(
                    self._client.aio.models.generate_content(
                        model=model,
                        contents=contents,
                        config=effective_config,
                    ),
                    timeout=self._timeout_seconds,
                )
            raise


MAX_PROMPT_MENU_ITEMS = 50
MAX_AUDIO_BYTES = 10 * 1024 * 1024  # 10 MB inline limit
_TOKEN_RE = re.compile(r"[a-z0-9]+")
_EVIDENCE_OVERLAP_THRESHOLD = 0.80

# Canonical word-boundary keywords per EUAllergen (folded Vietnamese & English)
# used for deterministic evidence verification when LLM omits `evidence_span`.
_EU_ALLERGEN_BY_CANONICAL_NAME: dict[str, EUAllergen] = {e.name: e for e in EUAllergen}

_ALLERGEN_EVIDENCE_KEYWORDS: dict[str, tuple[str, ...]] = {
    EUAllergen.PEANUTS.value: ("dau phong", "lac", "peanut", "peanuts"),
    EUAllergen.SOYBEANS.value: (
        "dau nanh",
        "dau hu",
        "tau hu",
        "bun dau",
        "tuong",
        "soy",
        "soybean",
    ),
    EUAllergen.EGGS.value: ("trung", "egg", "eggs", "op la", "cha trung"),
    EUAllergen.MILK.value: (
        "sua",
        "pho mai",
        "bo sua",
        "bo phap",
        "bo toi",
        "kem sua",
        "milk",
        "cheese",
        "dairy",
    ),
    EUAllergen.FISH.value: ("nuoc mam", "cha ca", "mam nem", "fish"),
    EUAllergen.CRUSTACEANS.value: ("tom", "cua", "ghe", "mam tom", "ruoc", "shrimp", "crab"),
    EUAllergen.MOLLUSCS.value: ("muc", "bach tuoc", "ngheu", "hau", "squid", "clam"),
    EUAllergen.GLUTEN.value: ("banh mi", "bot mi", "mi goi", "mi quang", "gluten", "wheat"),
    EUAllergen.TREE_NUTS.value: ("hat dieu", "hanh nhan", "oc cho", "hat de", "almond", "cashew"),
    EUAllergen.SESAME.value: ("vung", "dau me", "hat me", "me rang", "sesame"),
    EUAllergen.CELERY.value: ("can tay", "celery"),
    EUAllergen.MUSTARD.value: ("mu tat", "mustard"),
    EUAllergen.SULPHITES.value: ("sulfit", "sulphite", "sulfite", "ruou vang"),
    EUAllergen.LUPIN.value: ("lupin",),
}

# Ambiguous Vietnamese words where tone/diacritics distinguish completely
# different meanings ("cá" vs "ca"/"cà phê", "chao" vs "chào"/"cháo",
# "mè" vs "me"/"mẹ", "sò" vs "số"/"so", "ốc" vs "óc").  These are matched on
# Unicode word boundaries against diacritic-preserving lowercased text.
_ALLERGEN_ACCENTED_EVIDENCE_KEYWORDS: dict[str, tuple[str, ...]] = {
    EUAllergen.SOYBEANS.value: ("chao",),
    EUAllergen.FISH.value: ("cá",),
    EUAllergen.MOLLUSCS.value: ("sò", "ốc"),
    EUAllergen.SESAME.value: ("mè",),
}


def _tokenize_folded(text: str) -> list[str]:
    """Fold Vietnamese text (including đ/Đ -> d) and split into alphanumeric tokens."""
    return _TOKEN_RE.findall(fold_vietnamese(text))


def _exact_diacritic_word_matches(word: str, haystack: str) -> bool:
    """Match ``word`` on Unicode word boundaries while preserving Vietnamese diacritics."""
    nfc_word = unicodedata.normalize("NFC", word).lower()
    nfc_haystack = unicodedata.normalize("NFC", haystack).lower()
    return re.search(rf"(?<!\w){re.escape(nfc_word)}(?!\w)", nfc_haystack) is not None


def _span_matches_text(span: str, haystack: str) -> bool:
    """Return True if ``span`` appears in ``haystack`` on word boundaries or >=80% token overlap."""
    span_tokens = _tokenize_folded(span)
    haystack_tokens = _tokenize_folded(haystack)
    if not span_tokens or not haystack_tokens:
        return False

    span_phrase = f" {' '.join(span_tokens)} "
    haystack_phrase = f" {' '.join(haystack_tokens)} "
    if span_phrase in haystack_phrase:
        return True

    if len(span_tokens) >= 2:
        haystack_set = set(haystack_tokens)
        overlap = sum(1 for tok in span_tokens if tok in haystack_set) / len(span_tokens)
        return overlap >= _EVIDENCE_OVERLAP_THRESHOLD
    return False


def _find_allergen_keyword_in_text(allergen_value: str, haystack: str) -> str | None:
    """Search canonical word-boundary keywords for ``allergen_value`` inside ``haystack``."""
    for kw in _ALLERGEN_EVIDENCE_KEYWORDS.get(allergen_value, ()):
        if _span_matches_text(kw, haystack):
            return kw
    for accented_kw in _ALLERGEN_ACCENTED_EVIDENCE_KEYWORDS.get(allergen_value, ()):
        if _exact_diacritic_word_matches(accented_kw, haystack):
            return accented_kw
    return None


def _catalog_supports_allergen(
    allergen_value: str,
    evidence_span: str | None,
    catalog_item: MenuItem | None,
) -> bool:
    """Return True if ``catalog_item`` explicitly lists the allergen or matching ingredient."""
    if catalog_item is None:
        return False

    target_canonical = set(normalize_allergens([allergen_value], strict=False))
    base_allergens = catalog_item.base_allergens or []
    if base_allergens and target_canonical:
        catalog_canonical = set(normalize_allergens(base_allergens, strict=False))
        if target_canonical & catalog_canonical:
            return True

    ingredients = catalog_item.standard_ingredients or []
    if ingredients:
        joined_ingredients = " , ".join(str(ing) for ing in ingredients)
        if evidence_span and _span_matches_text(evidence_span, joined_ingredients):
            return True
        if _find_allergen_keyword_in_text(allergen_value, joined_ingredients) is not None:
            return True

    return False


def _verification_priority(warning: NLPAllergenWarning) -> tuple[int, int]:
    """Deterministic precedence for allergen deduplication (higher tuple wins)."""
    is_explicit = 1 if warning.source == DetectionSource.EXPLICIT.value else 0
    status_rank: dict[str | None, int] = {
        EvidenceVerificationStatus.VERIFIED_TEXT.value: 4,
        EvidenceVerificationStatus.UNVERIFIED_AUDIO.value: 3,
        EvidenceVerificationStatus.VERIFIED_CATALOG.value: 2,
        EvidenceVerificationStatus.INFERRED_CULINARY.value: 1,
        EvidenceVerificationStatus.DOWNGRADED_TO_INFERRED.value: 0,
        None: 1,
    }
    status_key = (
        str(warning.verification_status) if warning.verification_status is not None else None
    )
    return (is_explicit, status_rank.get(status_key, 1))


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

QUICK_POST_SYSTEM_INSTRUCTION_V1 = """\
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

QUICK_POST_SYSTEM_INSTRUCTION = """\
Bạn là trợ lý AI EcoBite chuyên bóc tách danh sách món ăn dư thừa cuối ca \
từ giọng nói hoặc văn bản tiếng Việt của chủ quán ăn/nhà hàng.

QUY TẮC BẮT BUỘC:
1. Menu Grounding: Đối chiếu món chủ quán nói với danh sách thực đơn gốc (JSON) được cung cấp.
   - Nếu khớp món trong thực đơn: gán đúng UUID vào `matched_menu_id`.
   - Nếu không có trong thực đơn: để `matched_menu_id = null`, TUYỆT ĐỐI KHÔNG tự bịa UUID.
2. Giá cả, số lượng & tiếng lóng Việt Nam:
   - Quy đổi tiếng lóng (VD: "20 cành", "20k", "hai chục" -> 20000; "45k" -> 45000).
   - Nếu có nhiều món, gắn đúng giá cho đúng món được nhắc tới, không gán nhầm sang món khác.
   - Nếu chủ quán nói số lượng mơ hồ ("mấy", "vài", "ít"), điền ước lượng nguyên dương >= 1
     và BẮT BUỘC ghi cảnh báo "Chưa rõ số lượng chính xác" vào `missing_fields_warning`.
   - Nếu chủ quán KHÔNG nói giá gốc và món khớp thực đơn: để `original_price = null`.
   - Nếu chủ quán KHÔNG ấn định giá bán xả: để `override_discounted_price = null`.
3. Thời gian nhận món (`pickup_start`, `pickup_end`):
   - Trả về định dạng `HH:MM:SS` (24 giờ), quy đổi mốc tương đối ("từ giờ", "3h chiều",
     "8h30 tối") dựa trên giờ hiện tại `Asia/Ho_Chi_Minh` được cung cấp.
   - Đảm bảo `pickup_end` phải lớn hơn `pickup_start`.
4. Cảnh báo dị ứng 2 tầng kèm bằng chứng (`evidence_span`) theo 14 nhóm EU FIC:
   - `EXPLICIT`: chủ quán nhắc trực tiếp nguyên liệu gây dị ứng — BAO GỒM cả nguyên liệu nằm
     trực tiếp trong tên món chủ quán nói (VD: "trứng muối" trong "Bánh bông lan trứng muối",
     "mắm tôm" trong "Bún đậu mắm tôm", "tôm" trong "Gỏi cuốn tôm thịt", "đậu phộng rang",
     "bánh mì"). BẮT BUỘC chép nguyên văn cụm từ đó vào `evidence_span`.
   - `INFERRED`: chỉ dùng khi nguyên liệu gây dị ứng KHÔNG được nhắc tên trực tiếp mà suy luận
     từ ẩm thực Việt hoặc `base_allergens`/`standard_ingredients` trong thực đơn (VD: "cơm sườn
     bì chả" -> nước mắm (Fish), chả chưng (Eggs)). Ghi nguyên liệu suy luận vào `evidence_span`.
   - Tuyệt đối KHÔNG gán `EXPLICIT` nếu không có cụm từ bằng chứng trực tiếp trong lời nói/văn bản.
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
        system_instruction: str = QUICK_POST_SYSTEM_INSTRUCTION,
        enable_menu_grounding: bool = True,
        enable_post_validation: bool = True,
        enable_evidence_verifier: bool = True,
    ) -> None:
        self.db = db
        self.gemini_client = gemini_client
        self._system_instruction = system_instruction
        self._enable_menu_grounding = enable_menu_grounding
        self._enable_post_validation = enable_post_validation
        self._enable_evidence_verifier = enable_evidence_verifier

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
        menu_items = menu_list[:MAX_PROMPT_MENU_ITEMS] if self._enable_menu_grounding else []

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
            system_instruction=self._system_instruction,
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

        if not self._enable_post_validation:
            return extraction

        return self._post_validate_extraction(
            extraction,
            full_catalog_map,
            raw_text=clean_text or None,
            has_audio=audio_bytes is not None,
            enable_evidence_verifier=self._enable_evidence_verifier,
        )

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
    def _verify_allergen_evidence(
        warning: NLPAllergenWarning,
        *,
        raw_text: str | None,
        catalog_item: MenuItem | None,
        has_audio: bool,
    ) -> NLPAllergenWarning:
        """Deterministically verify 2-tier allergen provenance (Spec 008).

        Never drops an allergen warning (preserving 100% safety recall); instead
        downgrades ungrounded EXPLICIT claims to INFERRED with an audit status.
        """
        allergen_value = str(warning.allergen)
        span = (warning.evidence_span or "").strip() or None

        if warning.source == DetectionSource.EXPLICIT.value:
            if raw_text:
                if span is not None and _span_matches_text(span, raw_text):
                    return warning.model_copy(
                        update={
                            "evidence_span": span,
                            "verification_status": EvidenceVerificationStatus.VERIFIED_TEXT,
                        }
                    )

                if span is None:
                    # Legacy/v1 fallback: evidence_span omitted — check canonical lexicon
                    matched_kw = _find_allergen_keyword_in_text(allergen_value, raw_text)
                    if matched_kw is not None:
                        return warning.model_copy(
                            update={
                                "evidence_span": matched_kw,
                                "verification_status": EvidenceVerificationStatus.VERIFIED_TEXT,
                            }
                        )

                # Multimodal audio+text: evidence not found in the short text note may
                # have been spoken in the audio clip — keep EXPLICIT as UNVERIFIED_AUDIO.
                if has_audio:
                    return warning.model_copy(
                        update={
                            "evidence_span": span,
                            "verification_status": EvidenceVerificationStatus.UNVERIFIED_AUDIO,
                        }
                    )

                reason_suffix = (
                    "[Hạ bậc từ EXPLICIT: không khớp bằng chứng trực tiếp trong văn bản]"
                    if span is not None
                    else "[Hạ bậc từ EXPLICIT: không có bằng chứng trực tiếp trong văn bản]"
                )
                return warning.model_copy(
                    update={
                        "source": DetectionSource.INFERRED,
                        "evidence_span": span,
                        "verification_status": EvidenceVerificationStatus.DOWNGRADED_TO_INFERRED,
                        "reason": f"{warning.reason} {reason_suffix}",
                    }
                )

            # Audio-only request without transcript
            if has_audio:
                return warning.model_copy(
                    update={
                        "evidence_span": span,
                        "verification_status": EvidenceVerificationStatus.UNVERIFIED_AUDIO,
                    }
                )
            return warning

        # INFERRED warning: distinguish catalog-backed vs general Vietnamese culinary inference
        if _catalog_supports_allergen(allergen_value, span, catalog_item):
            return warning.model_copy(
                update={
                    "evidence_span": span,
                    "verification_status": EvidenceVerificationStatus.VERIFIED_CATALOG,
                }
            )
        return warning.model_copy(
            update={
                "evidence_span": span,
                "verification_status": EvidenceVerificationStatus.INFERRED_CULINARY,
            }
        )

    @staticmethod
    def _post_validate_extraction(
        extraction: QuickPostExtractionResponse,
        full_catalog_map: dict[UUID, MenuItem],
        *,
        raw_text: str | None = None,
        has_audio: bool = False,
        enable_evidence_verifier: bool = True,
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
            catalog_item: MenuItem | None = None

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
                verified_warning = (
                    QuickPostService._verify_allergen_evidence(
                        allergen_warning,
                        raw_text=raw_text,
                        catalog_item=catalog_item,
                        has_audio=has_audio,
                    )
                    if enable_evidence_verifier
                    else allergen_warning
                )
                key = str(verified_warning.allergen)

                existing = deduped_allergens.get(key)
                if existing is None or _verification_priority(
                    verified_warning
                ) > _verification_priority(existing):
                    deduped_allergens[key] = verified_warning

            # Safety Backstop (Spec 008): deterministically backfill any catalog base_allergens
            # omitted by the LLM (e.g. under negation like "không hành không ớt") with
            # INFERRED + VERIFIED_CATALOG, never overwriting existing EXPLICIT warnings.
            if catalog_item is not None and catalog_item.base_allergens:
                for raw_base_allergen in catalog_item.base_allergens:
                    for canonical_name in normalize_allergens(
                        [str(raw_base_allergen)], strict=False
                    ):
                        eu_allergen = _EU_ALLERGEN_BY_CANONICAL_NAME.get(canonical_name)
                        if eu_allergen is None:
                            continue
                        key = eu_allergen.value
                        if key not in deduped_allergens:
                            deduped_allergens[key] = NLPAllergenWarning(
                                allergen=eu_allergen,
                                risk_level=AllergenRiskLevel.HIGH,
                                source=DetectionSource.INFERRED,
                                reason=f"Kế thừa an toàn từ thực đơn gốc ({catalog_item.name})",
                                evidence_span=str(raw_base_allergen),
                                verification_status=EvidenceVerificationStatus.VERIFIED_CATALOG,
                            )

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
            thinking_budget=settings.GEMINI_QUICK_POST_THINKING_BUDGET,
        )
    except ValueError:
        logger.warning("Quick-Post: Gemini API key not configured — running in degraded mode")
        resolved_client = None
    return QuickPostService(db, gemini_client=resolved_client)
