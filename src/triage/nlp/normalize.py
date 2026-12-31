"""Deterministic Bangla/Banglish text normalization for NLP extraction.

Implements Task 1 (``docs/10_NLP_EXTRACTION.md`` section 3) using only the
Python standard library. The module canonicalizes Unicode form, digits,
punctuation, whitespace and (when requested) a small documented list of
unambiguous abbreviations.

Safety guarantees:
- ``NormalizedText.original`` is the exact input string, untouched.
- ``normalize_text`` keeps letter case.
- Symptom, negation and uncertainty words are never deleted or reordered.
- Normalizing twice equals normalizing once.
- Bangla words are never matched with ``\\b``/``\\w``; the explicit ASCII
  letter boundaries below are used only for ASCII abbreviations.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Final

__all__ = [
    "ABBREVIATIONS",
    "NormalizedText",
    "normalize_for_matching",
    "normalize_text",
]

# Read-only map of unambiguous shorthand to lowercase canonical words.
# Deliberately excluded are ambiguous entries such as "acc"
# (accident/account/according) and "unc" (uncle/unconscious): a wrong
# expansion would invent patient information, which this module must never do.
ABBREVIATIONS: Final[Mapping[str, str]] = MappingProxyType(
    {
        "y/o": "years old",
        "yr": "years",
        "yrs": "years",
        "hosp": "hospital",
        "amb": "ambulance",
    }
)

_DANDA: Final = "\u0964"
_ASCII_DIGITS: Final = "0123456789"

# Invisible characters removed by step 2: zero-width space, ZWNJ, ZWJ,
# word joiner and byte-order mark. Written as escapes, never raw characters.
_INVISIBLE_RE: Final = re.compile("[\u200b\u200c\u200d\u2060\ufeff]")

# Runs of the same sentence mark collapse to one. Period is excluded so the
# ellipsis "..." is preserved.
_REPEATED_MARKS_RE: Final = re.compile(r"([\u0964,?!])\1+")

# Whitespace before a punctuation mark is removed (newlines are kept).
_SPACE_BEFORE_MARK_RE: Final = re.compile(r"[^\S\n]*([\u0964,?!.])")

# One space after danda/?/! when text follows. Closing quotes and brackets stay
# attached to the mark.
_SPACE_AFTER_STRONG_MARK_RE: Final = re.compile(
    r"([\u0964?!])(?=[^\s\u0964,?!.\"')\]])"
)

# Commas and periods gain a space before text. Between two digits they are part
# of a number ("1,000", "37.5") and stay unchanged.
_SPACE_AFTER_COMMA_OR_PERIOD_RE: Final = re.compile(
    r"([,.])(?=[^\s\d\u0964,?!.\"')\]])|(?<=[^\s\d.,])([,.])(?=\d)"
)

# Any horizontal whitespace: space, tab, NBSP and other Unicode spaces.
_HORIZONTAL_SPACE_RE: Final = re.compile(r"[^\S\n]+")


def _build_digit_translation() -> dict[int, str]:
    """Map Bengali, Arabic-Indic and Extended Arabic-Indic digits to ASCII."""
    table: dict[int, str] = {}
    for offset in range(10):
        ascii_digit = str(offset)
        table[0x09E6 + offset] = ascii_digit  # Bengali ০-৯
        table[0x0660 + offset] = ascii_digit  # Arabic-Indic ٠-٩
        table[0x06F0 + offset] = ascii_digit  # Extended Arabic-Indic ۰-۹
    return table


def _build_punctuation_translation() -> dict[int, str]:
    """Map punctuation variants to standard ASCII or danda forms."""
    table: dict[int, str] = {
        0x0965: _DANDA,  # double danda
        0x09F7: _DANDA,  # Bengali currency numerator four, typed as danda
        ord("|"): _DANDA,
        0x2026: "...",  # ellipsis character
    }
    for code_point in (0x201C, 0x201D, 0x201E, 0x201F):
        table[code_point] = '"'
    for code_point in (0x2018, 0x2019, 0x201A, 0x201B):
        table[code_point] = "'"
    for code_point in range(0x2010, 0x2016):
        table[code_point] = "-"
    table[0x2212] = "-"  # minus sign
    return table


_DIGIT_TRANSLATION: Final = _build_digit_translation()
_PUNCTUATION_TRANSLATION: Final = _build_punctuation_translation()

# Whole-word ASCII abbreviations: letters are the only boundary, so "65yrs"
# matches while "hospital" and "lamb" do not. Bangla words are untouched.
_ABBREVIATION_PATTERN: Final = "|".join(
    re.escape(key) for key in sorted(ABBREVIATIONS, key=len, reverse=True)
)
_ABBREVIATION_RE: Final = re.compile(
    rf"(?<![A-Za-z])(?:{_ABBREVIATION_PATTERN})(?![A-Za-z])",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class NormalizedText:
    """Original caller text plus its deterministic normalized form.

    Attributes:
        original: The input string exactly as received.
        normalized: The canonical string used by downstream extraction.
    """

    original: str
    normalized: str


def _normalize_punctuation(text: str) -> str:
    """Apply punctuation translation, repeat collapse and spacing rules."""
    text = text.translate(_PUNCTUATION_TRANSLATION)
    # Remove spaces first, so that "! ! !" also collapses to one mark.
    text = _SPACE_BEFORE_MARK_RE.sub(r"\1", text)
    text = _REPEATED_MARKS_RE.sub(r"\1", text)
    text = _SPACE_AFTER_STRONG_MARK_RE.sub(r"\1 ", text)
    text = _SPACE_AFTER_COMMA_OR_PERIOD_RE.sub(r"\1\2 ", text)
    return text


def _normalize_whitespace(text: str) -> str:
    """Collapse horizontal whitespace, trim lines and drop blank lines."""
    lines: list[str] = []
    for raw_line in text.split("\n"):
        line = _HORIZONTAL_SPACE_RE.sub(" ", raw_line).strip()
        if line:
            lines.append(line)
    return "\n".join(lines)


def _expand_abbreviations(text: str) -> str:
    """Expand whole-word ASCII abbreviations, spacing after digits."""

    def _replace(match: re.Match[str]) -> str:
        replacement = ABBREVIATIONS[match.group(0).lower()]
        start = match.start()
        if start > 0 and text[start - 1] in _ASCII_DIGITS:
            return f" {replacement}"
        return replacement

    return _ABBREVIATION_RE.sub(_replace, text)


def normalize_text(text: str, *, expand_abbreviations: bool = False) -> NormalizedText:
    """Normalize Bangla/Banglish emergency text deterministically.

    Steps run in this fixed order: NFC, line-ending normalization, invisible
    character removal, digit conversion, punctuation rules, whitespace rules,
    optional abbreviation expansion, and a final NFC pass.

    Args:
        text: Raw caller text. It is never modified or discarded.
        expand_abbreviations: Expand the documented ASCII shorthand list.

    Returns:
        A frozen ``NormalizedText`` whose ``original`` is ``text`` exactly as
        received and whose ``normalized`` is the deterministic result.
    """
    original = text
    normalized = unicodedata.normalize("NFC", text)
    normalized = normalized.replace("\r\n", "\n").replace("\r", "\n")
    normalized = _INVISIBLE_RE.sub("", normalized)
    normalized = normalized.translate(_DIGIT_TRANSLATION)
    normalized = _normalize_punctuation(normalized)
    normalized = _normalize_whitespace(normalized)
    if expand_abbreviations:
        normalized = _expand_abbreviations(normalized)
    normalized = unicodedata.normalize("NFC", normalized)
    return NormalizedText(original=original, normalized=normalized)


def normalize_for_matching(text: str) -> str:
    """Return normalized, abbreviation-expanded, lowercase text for matching.

    Task 2 uses this on both caller text and keyword/location aliases so the
    two sides are compared in the same canonical form.
    """
    return normalize_text(text, expand_abbreviations=True).normalized.lower()
