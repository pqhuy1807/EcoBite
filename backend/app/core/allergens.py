"""Canonical 14 EU FIC allergen normalization and SQL exclusion-token expansion.

Implements AGENTS.md Guardrail #6 (14 EU FIC allergens, Vietnamese-aware) and
feeds the Layer 1 SQL Allergen Hard Filter in ``recommendation_repo.py``.

All normalization is deterministic and rule-based — never delegated to Gemini
or any fuzzy AI match — so allergen exclusion is a hard safety invariant.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Sequence

from app.schemas.nlp import EUAllergen

# --------------------------------------------------------------------------- #
# Normalization helpers
# --------------------------------------------------------------------------- #

_WORD_RE = re.compile(r"[a-z0-9]+")


def fold_vietnamese(text: str) -> str:
    """Lowercase, fold ``đ``/``Đ`` → ``d``, strip accents/diacritics, collapse whitespace.

    ``đ`` must be folded *before* NFD decomposition because NFD turns ``đ`` into
    ``d`` + a combining stroke that would otherwise be dropped by the Mn filter,
    yielding the correct ``d`` either way — but folding explicitly is clearer.
    """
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
_ALLERGEN_SYNONYMS: dict[str, list[str]] = {
    # --- Peanuts (Đậu phộng) ---
    "dau phong": ["PEANUTS"],
    "peanuts": ["PEANUTS"],
    "lac": ["PEANUTS"],
    "dau": ["PEANUTS"],  # short form, kept >= 3 chars for SQL safety
    # --- Soybeans (Đậu nành) ---
    "dau nanh": ["SOYBEANS"],
    "soybeans": ["SOYBEANS"],
    "dau dau": ["SOYBEANS"],
    # --- Eggs (Trứng) ---
    "trung": ["EGGS"],
    "eggs": ["EGGS"],
    "trung ga": ["EGGS"],
    # --- Milk/Dairy (Sữa) ---
    "sua": ["MILK"],
    "milk": ["MILK"],
    "sua bo": ["MILK"],
    # --- Fish (Cá/Nước mắm) ---
    "ca": ["FISH"],
    "fish": ["FISH"],
    "nuoc mam": ["FISH"],
    "ca nuoc mam": ["FISH"],
    # --- Crustaceans (Tôm/Cua) ---
    "tom": ["CRUSTACEANS"],
    "tom cua": ["CRUSTACEANS"],
    "cua": ["CRUSTACEANS"],
    "crustaceans": ["CRUSTACEANS"],
    # --- Molluscs (Nhuyễn thể) ---
    "nhuyen the": ["MOLLUSCS"],
    "molluscs": ["MOLLUSCS"],
    "nghieu": ["MOLLUSCS"],
    "so": ["MOLLUSCS"],
    "oc": ["MOLLUSCS"],
    # --- Cereals containing gluten (Bột mì/Bánh mì) ---
    "gluten": ["GLUTEN"],
    "bot mi": ["GLUTEN"],
    "banh mi": ["GLUTEN"],
    # --- Tree nuts (Hạt cây) ---
    "hat cay": ["TREE_NUTS"],
    "tree nuts": ["TREE_NUTS"],
    "dieu": ["TREE_NUTS"],
    "hanh nhan": ["TREE_NUTS"],
    # --- Sesame (Mè/Vừng) ---
    "me": ["SESAME"],
    "sesame": ["SESAME"],
    "vung": ["SESAME"],
    # --- Celery (Cần tây) ---
    "can tay": ["CELERY"],
    "celery": ["CELERY"],
    # --- Mustard (Mù tạt) ---
    "mu tat": ["MUSTARD"],
    "mustard": ["MUSTARD"],
    # --- Sulphites (Chất bảo quản Sulfit) ---
    "sulfit": ["SULPHITES"],
    "sulphites": ["SULPHITES"],
    "chat bao quan sulfit": ["SULPHITES"],
    # --- Lupin (Đậu Lupin) ---
    "lupin": ["LUPIN"],
    "dau lupin": ["LUPIN"],
    # --- Composite groups ---
    "hai san": ["CRUSTACEANS", "MOLLUSCS", "FISH"],
    "seafood": ["CRUSTACEANS", "MOLLUSCS", "FISH"],
    "thuy san": ["CRUSTACEANS", "MOLLUSCS", "FISH"],
}

# Minimum token length for SQL LIKE matching.  Tokens shorter than this would
# cause excessive false-positive collisions (e.g. "ca" matches "cà phê").
_SQL_TOKEN_MIN_LEN = 3


def _build_synonym_map() -> dict[str, list[str]]:
    """Augment the manual synonym map with direct enum-name / enum-value lookups.

    Each EUAllergen member contributes its normalized name and normalized value
    so that inputs like ``"PEANUTS"`` or ``"Peanuts (Đậu phộng)"`` resolve
    directly to the canonical key.
    """
    mapping: dict[str, list[str]] = dict(_ALLERGEN_SYNONYMS)
    for member in EUAllergen:
        name_norm = fold_vietnamese(member.name)
        value_norm = fold_vietnamese(member.value)
        mapping.setdefault(name_norm, []).append(member.name)
        mapping.setdefault(value_norm, []).append(member.name)
        # Also map each distinct clean word of the normalized value (>= 3 chars).
        for word in _WORD_RE.findall(value_norm):
            if len(word) >= _SQL_TOKEN_MIN_LEN:
                mapping.setdefault(word, []).append(member.name)
    return mapping


_SYNONYM_MAP = _build_synonym_map()


# --------------------------------------------------------------------------- #
# Public API: normalize_allergens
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


def _match_eu_allergen(value: str) -> list[str] | None:
    """Return canonical EUAllergen name(s) for a raw input string, or None."""
    if not value or not value.strip():
        return None
    normalized = fold_vietnamese(value)
    if not normalized:
        return None
    # Fast path: direct synonym lookup.
    if normalized in _SYNONYM_MAP:
        return _SYNONYM_MAP[normalized]
    return None


# --------------------------------------------------------------------------- #
# Public API: expand_sql_exclusion_terms
# --------------------------------------------------------------------------- #


def expand_sql_exclusion_terms(allergens: Sequence[str]) -> list[str]:
    """Generate safe, normalized SQL matching tokens from canonical allergen names.

    Given canonical EUAllergen names (e.g. ``["PEANUTS", "MILK"]``), produces a
    deduplicated list of lowercase, diacritic-folded tokens suitable for
    ``LIKE '%' || token || '%'`` matching in SQL.  Tokens shorter than
    ``_SQL_TOKEN_MIN_LEN`` characters are excluded to avoid false-positive
    collisions (e.g. ``"ca"`` would match ``"cà phê"``).

    Args:
        allergens: Canonical EUAllergen enum names (e.g. ``["PEANUTS"]``).

    Returns:
        Sorted list of safe SQL tokens, e.g. ``["dau phong", "peanuts"]``.
    """
    tokens: set[str] = set()
    for name in allergens:
        try:
            member = EUAllergen[name]
        except KeyError:
            # Unknown enum name — use the folded name itself as a fallback token.
            folded = fold_vietnamese(name)
            if len(folded) >= _SQL_TOKEN_MIN_LEN:
                tokens.add(folded)
            continue

        value_norm = fold_vietnamese(member.value)
        # Token 1: canonical enum name lowercase.
        enum_name = member.name.lower()
        if len(enum_name) >= _SQL_TOKEN_MIN_LEN:
            tokens.add(enum_name)
        # Token 2: full folded enum value (e.g. "peanuts (dau phong)").
        if len(value_norm) >= _SQL_TOKEN_MIN_LEN:
            tokens.add(value_norm)
        # Token 3+: distinct clean words from the folded value (>= 3 chars).
        for word in _WORD_RE.findall(value_norm):
            if len(word) >= _SQL_TOKEN_MIN_LEN:
                tokens.add(word)
        # Add known Vietnamese synonyms for this allergen (reverse lookup).
        for norm_key, canon_names in _SYNONYM_MAP.items():
            if member.name in canon_names and len(norm_key) >= _SQL_TOKEN_MIN_LEN:
                tokens.add(norm_key)

    return sorted(tokens)


__all__ = [
    "fold_vietnamese",
    "normalize_allergens",
    "expand_sql_exclusion_terms",
    "EUAllergen",
]
