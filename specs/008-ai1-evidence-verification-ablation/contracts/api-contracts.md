# API & Schema Contract: AI-1 Evidence-Grounded Allergen Verification (`008`)

> **⚠️ PERSONAL RESEARCH ENHANCEMENT (Phùng Quốc Huy — 100% Backward Compatible)**
> Endpoint unchanged: `POST /api/v1/ml/parse-dish-nlp` (RBAC: `STORE_PARTNER` with `Store.kyc_status == APPROVED`).

---

## 1. Backward-Compatible Schema Extension (`backend/app/schemas/nlp.py`)

### New Enum: `EvidenceVerificationStatus`

```python
class EvidenceVerificationStatus(StrEnum):
    VERIFIED_TEXT = "VERIFIED_TEXT"
    VERIFIED_CATALOG = "VERIFIED_CATALOG"
    DOWNGRADED_TO_INFERRED = "DOWNGRADED_TO_INFERRED"
    UNVERIFIED_AUDIO = "UNVERIFIED_AUDIO"
    INFERRED_CULINARY = "INFERRED_CULINARY"
```

### Extended Model: `NLPAllergenWarning`

| Field | Type | Default | Required by Existing Clients? | Description |
| :--- | :--- | :---: | :---: | :--- |
| `allergen` | `EUAllergen` | *(required)* | Yes | 14 EU FIC allergen category |
| `risk_level` | `AllergenRiskLevel` | `HIGH` | Yes | `HIGH` / `MEDIUM` / `LOW` |
| `source` | `DetectionSource` | *(required)* | Yes | `EXPLICIT` or `INFERRED` (may be downgraded from `EXPLICIT` → `INFERRED` by backend verifier) |
| `reason` | `str` | *(required)* | Yes | Short Vietnamese explanation |
| `evidence_span` *(NEW)* | `str \| None` | `None` | **No (optional)** | Exact quoted phrase from partner input (`EXPLICIT`) or catalog ingredient (`INFERRED`) |
| `verification_status` *(NEW)* | `EvidenceVerificationStatus \| None` | `None` | **No (optional)** | Deterministic backend verification outcome |

---

## 2. Example Response Payload (`200 OK`)

```json
{
  "pickup_start": "14:00:00",
  "pickup_end": "17:00:00",
  "items": [
    {
      "matched_menu_id": "22222222-2222-4222-8222-222222222202",
      "dish_name": "Bún thịt nướng chả giò",
      "quantity": 3,
      "original_price": 45000.0,
      "override_discounted_price": 20000.0,
      "side_components": ["đậu phộng rang"],
      "allergens": [
        {
          "allergen": "Peanuts (Đậu phộng)",
          "risk_level": "HIGH",
          "source": "EXPLICIT",
          "reason": "Chủ quán nhắc trực tiếp có đậu phộng rang",
          "evidence_span": "đậu phộng rang",
          "verification_status": "VERIFIED_TEXT"
        },
        {
          "allergen": "Fish (Cá/Nước mắm)",
          "risk_level": "HIGH",
          "source": "INFERRED",
          "reason": "Nước mắm chua ngọt trong thực đơn gốc",
          "evidence_span": "nước mắm",
          "verification_status": "VERIFIED_CATALOG"
        }
      ],
      "dietary_notes": [],
      "missing_fields_warning": []
    }
  ]
}
```

### Example of Hallucinated `EXPLICIT` Caught & Downgraded

When `raw_text = "Còn 4 phần cơm tấm sườn bì chả bán 25k đến 9h tối"` and LLM erroneously returns `source="EXPLICIT", evidence_span="trứng vịt"` (which does NOT appear in `raw_text`):

```json
{
  "allergen": "Eggs (Trứng)",
  "risk_level": "HIGH",
  "source": "INFERRED",
  "reason": "Chả trứng có trứng vịt [Hạ bậc từ EXPLICIT: không khớp bằng chứng trực tiếp trong văn bản]",
  "evidence_span": "trứng vịt",
  "verification_status": "DOWNGRADED_TO_INFERRED"
}
```
