"""Canonical 14 EU FIC allergen normalization and SQL exclusion-token expansion.

Implements AGENTS.md Guardrail #6 (14 EU FIC allergens, Vietnamese-aware) and
feeds the Layer 1 SQL Allergen Hard Filter in ``recommendation_repo.py``.

All normalization is deterministic and rule-based — never delegated to Gemini
or any fuzzy AI match — so allergen exclusion is a hard safety invariant.

``EUAllergen`` is defined here (in ``app.core``) and re-exported from
``app.schemas.nlp`` so ``app.core`` never imports ``app.schemas`` (preventing
circular imports).
"""

from __future__ import annotations

import unicodedata
from collections.abc import Sequence
from enum import StrEnum

# --------------------------------------------------------------------------- #
# 14 EU FIC Regulation Allergens (Song ngữ Anh - Việt)
# --------------------------------------------------------------------------- #


class EUAllergen(StrEnum):
    """14 nhóm chất dị ứng bắt buộc công khai theo Regulation (EU) No 1169/2011."""

    PEANUTS = "Peanuts (Đậu phộng)"
    SOYBEANS = "Soybeans (Đậu nành)"
    EGGS = "Eggs (Trứng)"
    MILK = "Milk/Dairy (Sữa)"
    FISH = "Fish (Cá/Nước mắm)"
    CRUSTACEANS = "Crustaceans (Tôm/Cua)"
    MOLLUSCS = "Molluscs (Nhuyễn thể: Nghêu/Sò/Ốc)"
    GLUTEN = "Cereals containing gluten (Bột mì/Bánh mì)"
    TREE_NUTS = "Tree nuts (Hạt cây: Điều, Hạnh nhân...)"
    SESAME = "Sesame (Mè/Vừng)"
    CELERY = "Celery (Cần tây)"
    MUSTARD = "Mustard (Mù tạt)"
    SULPHITES = "Sulphites (Chất bảo quản Sulfit)"
    LUPIN = "Lupin (Đậu Lupin)"


# --------------------------------------------------------------------------- #
# Normalization helpers
# --------------------------------------------------------------------------- #


def fold_vietnamese(text: str) -> str:
    """Lowercase, fold ``đ``/``Đ`` → ``d``, strip accents/diacritics, collapse whitespace."""
    text = text.lower().strip()
    text = text.replace("đ", "d").replace("Đ", "D")
    text = unicodedata.normalize("NFD", text)
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn")
    return " ".join(text.split())


# --------------------------------------------------------------------------- #
# Canonical synonym map  →  EUAllergen enum name(s)
# --------------------------------------------------------------------------- #

# Entries map a normalized (folded) input string to one or more canonical
# EUAllergen enum *names* (e.g. ``"PEANUTS"``).  Composite groups such as
# ``"hải sản"`` expand to multiple allergens.
# NOTE: Avoid ambiguous single words ("dau", "hanh", "cay", "can", "nuoc",
# "the", "containing", "nuts") that cause cross-allergen or non-allergen
# false positives in Vietnamese text and SQL LIKE filters.
_ALLERGEN_SYNONYMS: dict[str, tuple[str, ...]] = {
    # --- Peanuts (Đậu phộng) ---
    "dau phong": ("PEANUTS",),
    "peanut": ("PEANUTS",),
    "peanuts": ("PEANUTS",),
    "lac": ("PEANUTS",),
    "lac rang": ("PEANUTS",),
    # --- Soybeans (Đậu nành) ---
    "dau nanh": ("SOYBEANS",),
    "soy": ("SOYBEANS",),
    "soybean": ("SOYBEANS",),
    "soybeans": ("SOYBEANS",),
    "dau hu": ("SOYBEANS",),
    "tau hu": ("SOYBEANS",),
    "dau dau": ("SOYBEANS",),
    # --- Eggs (Trứng) ---
    "trung": ("EGGS",),
    "egg": ("EGGS",),
    "eggs": ("EGGS",),
    "trung ga": ("EGGS",),
    "trung vit": ("EGGS",),
    "trung muoi": ("EGGS",),
    # --- Milk/Dairy (Sữa) ---
    "sua": ("MILK",),
    "milk": ("MILK",),
    "dairy": ("MILK",),
    "milk/dairy": ("MILK",),
    "milk (sua)": ("MILK",),
    "sua bo": ("MILK",),
    "sua tuoi": ("MILK",),
    "pho mai": ("MILK",),
    # --- Fish (Cá/Nước mắm) ---
    "ca": ("FISH",),
    "fish": ("FISH",),
    "nuoc mam": ("FISH",),
    "ca nuoc mam": ("FISH",),
    "ca/nuoc mam": ("FISH",),
    "cha ca": ("FISH",),
    # --- Crustaceans (Tôm/Cua) ---
    "tom": ("CRUSTACEANS",),
    "tom cua": ("CRUSTACEANS",),
    "tom/cua": ("CRUSTACEANS",),
    "cua": ("CRUSTACEANS",),
    "ghe": ("CRUSTACEANS",),
    "mam tom": ("CRUSTACEANS",),
    "shrimp": ("CRUSTACEANS",),
    "crab": ("CRUSTACEANS",),
    "crustacean": ("CRUSTACEANS",),
    "crustaceans": ("CRUSTACEANS",),
    # --- Molluscs (Nhuyễn thể) ---
    "nhuyen the": ("MOLLUSCS",),
    "mollusc": ("MOLLUSCS",),
    "molluscs": ("MOLLUSCS",),
    "ngheu": ("MOLLUSCS",),
    "nghieu": ("MOLLUSCS",),
    "so": ("MOLLUSCS",),
    "oc": ("MOLLUSCS",),
    "muc": ("MOLLUSCS",),
    "hau": ("MOLLUSCS",),
    # --- Cereals containing gluten (Bột mì/Bánh mì) ---
    "gluten": ("GLUTEN",),
    "wheat": ("GLUTEN",),
    "cereals": ("GLUTEN",),
    "cereals containing gluten": ("GLUTEN",),
    "bot mi": ("GLUTEN",),
    "banh mi": ("GLUTEN",),
    "lua mi": ("GLUTEN",),
    # --- Tree nuts (Hạt cây) ---
    "hat cay": ("TREE_NUTS",),
    "tree nut": ("TREE_NUTS",),
    "tree nuts": ("TREE_NUTS",),
    "tree_nuts": ("TREE_NUTS",),
    "hat dieu": ("TREE_NUTS",),
    "dieu": ("TREE_NUTS",),
    "hanh nhan": ("TREE_NUTS",),
    "oc cho": ("TREE_NUTS",),
    "cashew": ("TREE_NUTS",),
    "almond": ("TREE_NUTS",),
    # --- Sesame (Mè/Vừng) ---
    "me": ("SESAME",),
    "sesame": ("SESAME",),
    "vung": ("SESAME",),
    "dau me": ("SESAME",),
    "hat me": ("SESAME",),
    "me rang": ("SESAME",),
    # --- Celery (Cần tây) ---
    "can tay": ("CELERY",),
    "celery": ("CELERY",),
    # --- Mustard (Mù tạt) ---
    "mu tat": ("MUSTARD",),
    "mustard": ("MUSTARD",),
    # --- Sulphites (Chất bảo quản Sulfit) ---
    "sulfit": ("SULPHITES",),
    "sulfite": ("SULPHITES",),
    "sulfites": ("SULPHITES",),
    "sulphite": ("SULPHITES",),
    "sulphites": ("SULPHITES",),
    "chat bao quan sulfit": ("SULPHITES",),
    # --- Lupin (Đậu Lupin) ---
    "lupin": ("LUPIN",),
    "dau lupin": ("LUPIN",),
    # --- Composite groups ---
    "hai san": ("CRUSTACEANS", "MOLLUSCS", "FISH"),
    "seafood": ("CRUSTACEANS", "MOLLUSCS", "FISH"),
    "thuy san": ("CRUSTACEANS", "MOLLUSCS", "FISH"),
}

# Accented Vietnamese SQL LIKE tokens (>= 3 chars) so SQLite and PostgreSQL
# LOWER() — which do NOT fold Vietnamese diacritics — match Vietnamese-only
# labels (including non-ASCII initial letters Đ/Ố where SQLite LOWER() is ASCII-only).
_ALLERGEN_ACCENTED_SQL_TERMS: dict[str, tuple[str, ...]] = {
    "PEANUTS": ("đậu phộng", "Đậu phộng", "lạc"),
    "SOYBEANS": ("đậu nành", "Đậu nành", "đậu hũ", "Đậu hũ", "tàu hũ"),
    "EGGS": ("trứng", "trứng gà", "trứng vịt", "trứng muối"),
    "MILK": ("sữa", "sữa bò", "sữa tươi", "phô mai"),
    "FISH": ("nước mắm", "chả cá", "mắm cá", "hải sản", "thủy sản"),
    "CRUSTACEANS": ("tôm", "cua", "ghẹ", "mắm tôm", "hải sản", "thủy sản"),
    "MOLLUSCS": ("nhuyễn thể", "nghêu", "nghiêu", "mực", "hàu", "hải sản", "thủy sản"),
    "GLUTEN": ("bột mì", "bánh mì", "lúa mì"),
    "TREE_NUTS": ("hạt cây", "hạt điều", "điều", "Điều", "hạnh nhân", "óc chó", "Óc chó"),
    "SESAME": ("vừng", "dầu mè", "hạt mè", "mè rang"),
    "CELERY": ("cần tây",),
    "MUSTARD": ("mù tạt",),
    "SULPHITES": ("chất bảo quản sulfit", "sulfit"),
    "LUPIN": ("đậu lupin", "Đậu lupin"),
}

# Exact-match 2-character Vietnamese allergen labels (used with SQL `IN (...)`
# rather than `LIKE '%..%'` so "cá"/"mè"/"sò"/"ốc" match standalone labels
# without colliding with "cà phê", "kem", "sốt", etc.).
_ALLERGEN_EXACT_SQL_TERMS: dict[str, tuple[str, ...]] = {
    "FISH": ("ca", "cá", "Cá"),
    "MOLLUSCS": ("so", "sò", "Sò", "oc", "ốc", "Ốc"),
    "SESAME": ("me", "mè", "Mè"),
}

# Minimum token length for SQL LIKE matching.  Tokens shorter than this would
# cause excessive false-positive collisions (e.g. "ca" matches "cà phê").
_SQL_TOKEN_MIN_LEN = 3


def _build_synonym_map() -> dict[str, list[str]]:
    """Build a fresh synonym map augmented with direct enum-name / enum-value lookups.

    Each ``EUAllergen`` member contributes its normalized name, full normalized
    value, and parenthetical label — never arbitrary split words.
    """
    mapping: dict[str, list[str]] = {k: list(v) for k, v in _ALLERGEN_SYNONYMS.items()}
    for member in EUAllergen:
        name_norm = fold_vietnamese(member.name)
        value_norm = fold_vietnamese(member.value)
        for key in (name_norm, value_norm):
            bucket = mapping.setdefault(key, [])
            if member.name not in bucket:
                bucket.append(member.name)
    return mapping


_SYNONYM_MAP = _build_synonym_map()


# --------------------------------------------------------------------------- #
# Public API: normalize_allergens & canonicalize_allergen_label
# --------------------------------------------------------------------------- #


def normalize_allergens(values: Sequence[str], *, strict: bool = True) -> list[str]:
    """Normalize raw allergen inputs to canonical EUAllergen enum names.

    Args:
        values: Raw allergen strings, e.g. ``["đậu phộng", "Hải sản", "sữa"]``
            or enum values like ``"Peanuts (Đậu phộng)"``.
        strict: When ``True`` (default), raise ``ValueError`` on any input
            string that cannot be mapped to a canonical allergen.  When
            ``False``, unrecognized strings are silently skipped.

    Returns:
        Deduplicated canonical enum names (e.g. ``["PEANUTS", "MILK"]``),
        preserving first-seen order.  Composite ``"Hải sản"`` expands to
        ``["CRUSTACEANS", "MOLLUSCS", "FISH"]``.

    Raises:
        ValueError: If ``strict=True`` and an input string is unrecognized.
    """
    result: list[str] = []
    for value in values:
        if not value or not value.strip():
            continue  # skip blank inputs
        key = _match_eu_allergen(value)
        if key:
            for canon in key:
                if canon not in result:
                    result.append(canon)
        elif strict:
            raise ValueError(
                f"Không nhận dạng chất gây dị ứng: '{value}'. "
                f"Các giá trị hợp lệ: {', '.join(m.name for m in EUAllergen)}, "
                f"hoặc tên tiếng Việt/Anh (ví dụ: 'đậu phộng', 'sữa', 'Hải sản')."
            )
    return result


def canonicalize_allergen_labels(values: Sequence[str]) -> list[str]:
    """Map raw allergen labels to canonical ``EUAllergen.value`` strings when recognized.

    Unrecognized non-blank strings are preserved verbatim so custom merchant
    warnings are never silently dropped.
    """
    canonical_labels: list[str] = []
    for raw in values:
        text = str(raw).strip()
        if not text:
            continue
        matched = normalize_allergens([text], strict=False)
        if matched:
            for name in matched:
                label = EUAllergen[name].value
                if label not in canonical_labels:
                    canonical_labels.append(label)
        elif text not in canonical_labels:
            canonical_labels.append(text)
    return canonical_labels


def _match_eu_allergen(value: str) -> list[str] | None:
    """Return canonical EUAllergen name(s) for a raw input string, or None.

    Supports both direct synonym lookups and bilingual parenthetical labels
    such as ``"Milk (Sữa)"``, ``"Fish (Nước mắm)"``, or ``"Hải sản (Seafood)"``
    without splitting arbitrary individual words.
    """
    if not value or not value.strip():
        return None
    normalized = fold_vietnamese(value)
    if not normalized:
        return None
    # Fast path: direct synonym lookup.
    if normalized in _SYNONYM_MAP:
        return list(_SYNONYM_MAP[normalized])

    # Bilingual parenthetical / slash-separated structured labels, e.g. "Milk (Sữa)".
    matched: list[str] = []
    if "(" in normalized and ")" in normalized:
        prefix, _, rest = normalized.partition("(")
        inside, _, suffix = rest.rpartition(")")
        candidates = [prefix.strip(), inside.strip(), suffix.strip()]
        expanded_parts: list[str] = []
        for part in candidates:
            if not part:
                continue
            expanded_parts.append(part)
            for sub in part.replace(",", "/").split("/"):
                cleaned = sub.strip()
                if cleaned and cleaned != part:
                    expanded_parts.append(cleaned)
        for part in expanded_parts:
            if part in _SYNONYM_MAP:
                for canon in _SYNONYM_MAP[part]:
                    if canon not in matched:
                        matched.append(canon)
    return matched or None


def normalize_allergens_preserve_unknown(values: Sequence[str]) -> list[str]:
    """Fail-closed allergen normalization: canonicalize known labels, keep unknown raw ones.

    Used by Layer 1 SQL exclusion so legacy or custom allergen labels stored in
    user preferences can never be silently dropped before SQL filtering.
    """
    result: list[str] = []
    for raw in values:
        text = str(raw).strip()
        if not text:
            continue
        if text in EUAllergen.__members__:
            if text not in result:
                result.append(text)
            continue
        matched = _match_eu_allergen(text)
        if matched:
            for canon in matched:
                if canon not in result:
                    result.append(canon)
        elif text not in result:
            result.append(text)
    return result


# --------------------------------------------------------------------------- #
# Public API: expand_sql_exclusion_terms & expand_sql_exact_terms
# --------------------------------------------------------------------------- #


def _resolve_canonical_names(allergens: Sequence[str]) -> tuple[list[str], list[str]]:
    """Split input allergens into recognized canonical EUAllergen names and unknown raw values."""
    canonical: list[str] = []
    unknown: list[str] = []
    for raw in allergens:
        if not raw or not str(raw).strip():
            continue
        text = str(raw).strip()
        if text in EUAllergen.__members__:
            if text not in canonical:
                canonical.append(text)
            continue
        matched = normalize_allergens([text], strict=False)
        if matched:
            for name in matched:
                if name not in canonical:
                    canonical.append(name)
        else:
            unknown.append(text)
    return canonical, unknown


def expand_sql_exclusion_terms(allergens: Sequence[str]) -> list[str]:
    """Generate safe SQL ``LIKE`` tokens (folded + accented Vietnamese, len >= 3).

    Accepts canonical EUAllergen names (e.g. ``["PEANUTS", "MILK"]``) as well as
    raw Vietnamese/English labels (e.g. ``["sữa", "Hải sản"]``), producing a
    deduplicated list of tokens with length >= ``_SQL_TOKEN_MIN_LEN`` suitable
    for ``LOWER(col) LIKE '%' || token || '%'`` matching on both PostgreSQL and
    SQLite.
    """
    canonical_names, unknown_raws = _resolve_canonical_names(allergens)
    tokens: set[str] = set()

    for name in canonical_names:
        member = EUAllergen[name]
        enum_name = member.name.lower()
        if len(enum_name) >= _SQL_TOKEN_MIN_LEN:
            tokens.add(enum_name)

        value_norm = fold_vietnamese(member.value)
        if len(value_norm) >= _SQL_TOKEN_MIN_LEN:
            tokens.add(value_norm)

        value_lower = member.value.lower().strip()
        if len(value_lower) >= _SQL_TOKEN_MIN_LEN:
            tokens.add(value_lower)

        # Known folded Vietnamese & English synonyms for this allergen (>= 3 chars).
        for norm_key, canon_names in _SYNONYM_MAP.items():
            if member.name in canon_names and len(norm_key) >= _SQL_TOKEN_MIN_LEN:
                tokens.add(norm_key)

        # Curated accented Vietnamese terms (>= 3 chars) so SQLite/Postgres LOWER()
        # catches Vietnamese-only allergen labels without needing unaccent().
        for accented in _ALLERGEN_ACCENTED_SQL_TERMS.get(member.name, ()):
            if len(accented) >= _SQL_TOKEN_MIN_LEN:
                tokens.add(accented)

    for raw in unknown_raws:
        folded = fold_vietnamese(raw)
        if len(folded) >= _SQL_TOKEN_MIN_LEN:
            tokens.add(folded)
        raw_lower = raw.lower().strip()
        if len(raw_lower) >= _SQL_TOKEN_MIN_LEN:
            tokens.add(raw_lower)

    return sorted(tokens)


def expand_sql_exact_terms(allergens: Sequence[str]) -> list[str]:
    """Generate exact-match SQL tokens for short (2-char) Vietnamese allergen labels.

    Used alongside :func:`expand_sql_exclusion_terms` via ``IN (...)`` so short
    labels like ``"Cá"``, ``"Sò"``, ``"Ốc"``, ``"Mè"`` are excluded with zero
    leakage without triggering false-positive substring collisions.
    """
    canonical_names, _ = _resolve_canonical_names(allergens)
    exact_tokens: set[str] = set()
    for name in canonical_names:
        exact_tokens.update(_ALLERGEN_EXACT_SQL_TERMS.get(name, ()))
    return sorted(exact_tokens)


__all__ = [
    "EUAllergen",
    "fold_vietnamese",
    "normalize_allergens",
    "normalize_allergens_preserve_unknown",
    "canonicalize_allergen_labels",
    "expand_sql_exclusion_terms",
    "expand_sql_exact_terms",
]
