"""Multilingual deterministic emergency keyword maps and phrase matchers.

All matching is performed on text normalized by
``triage.nlp.normalize.normalize_for_matching`` so Bangla digits, Unicode forms,
case, punctuation spacing, and abbreviations are canonical before matching.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Mapping, Sequence
from functools import lru_cache
from pathlib import Path
from typing import Any

from triage.core.enums import Breathing, Consciousness, ExtractionMethod
from triage.core.models import ExtractionResult, PatientFields
from triage.nlp.normalize import normalize_for_matching

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_ALIASES_PATH = REPO_ROOT / "data" / "graph" / "location_aliases.json"

SYMPTOM_CODES: tuple[str, ...] = (
    "chest_pain",
    "breathing_difficulty",
    "bleeding",
    "fracture",
    "burn",
    "fever",
    "headache",
    "dizziness",
    "vomiting",
    "seizure",
    "poisoning",
    "allergic_reaction",
    "abdominal_pain",
    "weakness",
)

# Lowercase canonical phrases after ``normalize_for_matching``. Bangla and
# Banglish spellings are deliberately listed explicitly rather than inferred.
SYMPTOM_KEYWORDS: Mapping[str, tuple[str, ...]] = {
    "chest_pain": (
        "chest pain",
        "chest tightness",
        "buke byatha",
        "buke betha",
        "buke chap lagche",
        "বুকে ব্যথা",
        "বুক জ্বালাপোড়া",
        "বুকে চাপ লাগছে",
        "বুক ব্যথা",
    ),
    "breathing_difficulty": (
        "difficulty breathing",
        "shortness of breath",
        "trouble breathing",
        "breathing difficulty",
        "shash nite koshto",
        "shash kosto",
        "shash nite kosto",
        "shashkoshto",
        "শ্বাস নিতে কষ্ট",
        "শ্বাসকষ্ট",
        "শ্বাস কষ্ট",
        "শ্বাস কষ্ট হচ্ছে",
    ),
    "bleeding": (
        "bleeding",
        "active bleeding",
        "rokto pot hocche",
        "rokto ber hocche",
        "রক্তপাত হচ্ছে",
        "রক্তপাত",
        "রক্ত বের হচ্ছে",
    ),
    "fracture": (
        "fracture",
        "broken bone",
        "har bhengeche",
        "hat bhengeche",
        "pa bhengeche",
        "হাড় ভেঙেছে",
        "হাত ভেঙেছে",
        "পা ভেঙেছে",
    ),
    "burn": (
        "burn injury",
        "burn",
        "pure geche",
        "agune pureche",
        "পুড়ে গেছে",
        "আগুনে পুড়েছে",
    ),
    "fever": (
        "fever",
        "high fever",
        "jor ache",
        "koto jor",
        "জ্বর আছে",
        "জ্বর",
        "উচ্চ জ্বর",
    ),
    "headache": (
        "headache",
        "matha byatha",
        "matha betha",
        "মাথাব্যথা",
        "মাথা ব্যথা করছে",
        "মাথা ব্যথা",
    ),
    "dizziness": (
        "dizziness",
        "feeling dizzy",
        "matha ghurche",
        "matha ghure jacche",
        "মাথা ঘুরছে",
        "মাথা ঘুরে যাচ্ছে",
    ),
    "vomiting": (
        "vomiting",
        "bomi hocche",
        "bomi korche",
        "বমি হচ্ছে",
        "বমি করছে",
        "বমি",
    ),
    "seizure": (
        "seizure",
        "khincuni hocche",
        "khincuni legeche",
        "খিঁচুনি হচ্ছে",
        "খিঁচুনি লেগেছে",
        "খিঁচুনি",
    ),
    "poisoning": (
        "poisoning",
        "bish kheyche",
        "bish kheyeche",
        "বিষ খেয়েছে",
        "বিষ খেয়েছে",
    ),
    "allergic_reaction": (
        "allergic reaction",
        "allergy hocche",
        "allergy",
        "অ্যালার্জি হচ্ছে",
        "অ্যালার্জি",
    ),
    "abdominal_pain": (
        "abdominal pain",
        "stomach pain",
        "pete byatha",
        "pete betha",
        "pet betha",
        "পেটে ব্যথা",
        "পেট ব্যথা",
    ),
    "weakness": (
        "weakness",
        "durbalota",
        "shorir durbal",
        "দুর্বলতা",
        "শরীর দুর্বল",
    ),
}

SYMPTOM_NEGATION_PREFIX_RE = re.compile(
    r"(?:\b(?:no|not|without|denies?|denied|negative for|absent)\b|"
    r"(?:^|\s)(?:না|নেই|নাই|ছাড়া))\s*$",
    re.IGNORECASE,
)
SYMPTOM_NEGATION_SUFFIX_RE = re.compile(
    r"^\s*(?:(?:is|are|was|were|seems?|appears?)\s+)?"
    r"(?:not\s+present|absent|negative|none|no|"
    r"হচ্ছে\s+না|করছে\s+না|লাগছে\s+না|হয়\s+নি|হয়নি|"
    r"নেই|নাই|না|নয়|নয়|নি)(?!\w)",
    re.IGNORECASE,
)

# Consciousness patterns. Precedence is documented in regex_extractor:
# negated-unconscious -> negated-conscious/unconscious -> positive-conscious.
NEGATED_UNCONSCIOUS_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"\b(?:not|no\s+longer|never|isn'?t|aren'?t)\s+"
        r"(?:unconscious|unresponsive|passed\s+out|fainted|in\s+a\s+coma)\b",
        re.I,
    ),
    re.compile(r"(?:অচেতন|অজ্ঞান|বেহুঁশ|বেহুশ)\s*(?:না|নয়|নয়|নেই|নাই)"),
    re.compile(
        r"\b(?:unconscious|ogyan|oggyan|ocheton|behush)\s+"
        r"(?:na|noy|noi|nai|nei)\b",
        re.I,
    ),
)
NEGATED_CONSCIOUS_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"\b(?:not|never|no\s+longer|isn'?t|aren'?t|cannot|can'?t|unable\s+to|"
        r"hardly|barely)\s+(?:fully\s+)?(?:conscious|awake|alert|responsive|"
        r"responding|talking|speaking)\b",
        re.I,
    ),
    re.compile(r"\bno\s+response\b", re.I),
    re.compile(
        r"(?:সচেতন\s*(?:না|নয়|নয়|নন|নেই|নাই)|"
        r"কথা\s*বল(?:ছে|তে\s*পারছে)\s*(?:না|নি)|"
        r"সাড়া\s*দিচ্ছে\s*(?:না|নি)|"
        r"জ্ঞান\s*(?:নেই|নাই|হারিয়েছে|হারিয়েছে|চলে\s*গেছে))"
    ),
    re.compile(
        r"\b(?:(?:conscious|socheton|shocheton|awake|alert)\s+"
        r"(?:na|noy|noi|nai|nei)|"
        r"(?:hush|hosh|sense|gyan)\s+(?:nai|nei|na|chole\s+geche|hariyeche)|"
        r"(?:kotha\s+bol(?:che|tese|te\s+parche)|shara\s+dicche|"
        r"response\s+dicche)\s+na)\b",
        re.I,
    ),
)
POSITIVE_UNCONSCIOUS_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"\b(?:unconscious|unresponsive|passed\s+out|fainted|in\s+a\s+coma)\b",
        re.I,
    ),
    re.compile(r"(?:অচেতন|অজ্ঞান|বেহুঁশ|বেহুশ)"),
    re.compile(r"\b(?:ogyan|oggyan|ocheton|behush)\b", re.I),
)
POSITIVE_CONSCIOUS_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(?:conscious|awake|alert|responsive|talking|speaking)\b", re.I),
    re.compile(r"(?:সচেতন|কথা\s*বলছে|সাড়া\s*দিচ্ছে|জ্ঞান\s*(?:আছে|ফিরেছে))"),
    re.compile(
        r"\b(?:(?:conscious|socheton|shocheton|hush|hosh|sense|gyan)\s+"
        r"(?:ache|ase|firche)|kotha\s+bol(?:che|tese)|shara\s+dicche)\b",
        re.I,
    ),
)

# Breathing patterns. Negated forms are checked before positive forms so
# "no difficulty breathing" / "শ্বাস নিতে কষ্ট হচ্ছে না" are not misclassified.
NEGATED_DIFFICULT_BREATHING_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"\b(?:no|without|not\s+having)\s+"
        r"(?:difficulty\s+breathing|breathing\s+difficulty|trouble\s+breathing|"
        r"shortness\s+of\s+breath|respiratory\s+distress)\b",
        re.I,
    ),
    re.compile(
        r"(?:শ্বাসকষ্ট|শ্বাস\s*নিতে\s*কষ্ট|শ্বাস\s*কষ্ট)"
        r"(?:\s*হচ্ছে)?\s*(?:নেই|নাই|না|নয়|নয়)"
    ),
    re.compile(
        r"\b(?:shash\s*nite\s*koshto|shash\s*nite\s*kosto|shashkoshto|"
        r"shash\s*koshto|shash\s*kosto)\s*(?:hocche\s+)?(?:nai|nei|na)\b",
        re.I,
    ),
)
NEGATED_NORMAL_BREATHING_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"\b(?:breathing\s+(?:is\s+)?(?:not|isn'?t)\s+(?:normal|fine|okay)|"
        r"breathing\s+(?:is\s+)?not\s+normal)\b",
        re.I,
    ),
    re.compile(
        r"(?:শ্বাস(?:-প্রশ্বাস)?\s*(?:স্বাভাবিক|ঠিক(?:\s*আছে)?)\s*(?:না|নয়|নয়|নেই|নাই))"
    ),
    re.compile(
        r"\b(?:shash(?:\s+proshash)?\s+(?:normal|thik(?:\s+ache)?)\s+"
        r"(?:na|noy|nai|nei))\b",
        re.I,
    ),
)
POSITIVE_ABSENT_BREATHING_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"\b(?:not\s+breathing|no\s+breathing|stopped\s+breathing|"
        r"ceased\s+breathing|absent\s+breathing|cannot\s+breathe|"
        r"can'?t\s+breathe|unable\s+to\s+breathe)\b",
        re.I,
    ),
    re.compile(
        r"(?:শ্বাস\s*(?:নিচ্ছে\s*না|নাই|নেই|বন্ধ|নিতে\s*পারছে\s*না)|"
        r"শ্বাস-প্রশ্বাস\s*(?:নেই|নাই|বন্ধ))"
    ),
    re.compile(
        r"\b(?:shash\s+(?:nicche|nitche|nitese)\s+na|shash\s+nei|"
        r"shash\s+nai|shash\s+bondho|shash\s+nite\s+parche\s+na)\b",
        re.I,
    ),
)
POSITIVE_DIFFICULT_BREATHING_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"\b(?:difficulty\s+breathing|trouble\s+breathing|"
        r"breathing\s+difficulty|shortness\s+of\s+breath|"
        r"labored\s+breathing|abnormal\s+breathing|gasping|"
        r"respiratory\s+distress)\b",
        re.I,
    ),
    re.compile(
        r"(?:শ্বাস\s*নিতে\s*কষ্ট(?:\s*হচ্ছে)?|শ্বাস\s*কষ্ট(?:\s*হচ্ছে)?|"
        r"শ্বাসকষ্ট|শ্বাস\s*আটকে\s*যাচ্ছে|শ্বাস\s*নিতে\s*কষ্ট)"
    ),
    re.compile(
        r"\b(?:shash\s*nite\s*koshto(?:\s+hocche)?|"
        r"shash\s*nite\s*kosto(?:\s+hocche)?|shash\s*koshto|"
        r"shash\s*kosto|shashkoshto)\b",
        re.I,
    ),
)
POSITIVE_NORMAL_BREATHING_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"\b(?:breathing\s+(?:is\s+)?(?:normal|normally|fine|regular)|"
        r"normal\s+breathing)\b",
        re.I,
    ),
    re.compile(r"(?:শ্বাস(?:-প্রশ্বাস)?\s*(?:স্বাভাবিক|ঠিক(?:\s*আছে)?))"),
    re.compile(r"\bshash(?:\s+proshash)?\s+(?:normal|thik\s+ache|thik\s+ase)\b", re.I),
)

AGE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bage\s*(?:is|=|:)?\s*(\d{1,3})\b", re.I),
    re.compile(r"\b(\d{1,3})\s*(?:years?\s*old|yr\s*old|yrs\s*old|years|yrs)\b", re.I),
    re.compile(r"\bboyosh\s*(?:is|=|:)?\s*(\d{1,3})\b", re.I),
    re.compile(r"(?:বয়স|বয়স)\s*(?:হলো|হল|:)?\s*(\d{1,3})"),
    re.compile(r"(\d{1,3})\s*বছর"),
)
UNCERTAINTY_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"\b(?:not\s+sure|unsure|uncertain|unclear|maybe|possibly|might\s+be|"
        r"don'?t\s+know|hard\s+to\s+tell|can'?t\s+tell|not\s+certain)\b",
        re.I,
    ),
    re.compile(
        r"(?:নিশ্চিত\s*না|জানি\s*না|জানা\s*নেই|জানা\s*নাই|বলতে\s*পারছি\s*না|"
        r"হয়তো|হয়তো|মনে\s*হয়|মনে\s*হয়|বোঝা\s*যাচ্ছে\s*না)"
    ),
    re.compile(
        r"\b(?:nishchit\s+na|janina|jani\s+na|jana\s+nei|jana\s+nai|"
        r"bolte\s+parchi\s+na|hoyto|mone\s+hoy|bujha\s+jacche\s+na)\b",
        re.I,
    ),
)


def _ascii_bounded_pattern(phrase: str) -> re.Pattern[str]:
    escaped = re.escape(phrase)
    if any(ord(ch) < 128 and ch.isalnum() for ch in phrase):
        return re.compile(rf"(?<![a-z0-9]){escaped}(?![a-z0-9])", re.IGNORECASE)
    return re.compile(escaped, re.IGNORECASE)


def _find_phrase_spans(
    text: str, phrases: Iterable[str]
) -> list[tuple[int, int, str]]:
    """Find non-overlapping phrase spans in ``text``; returns (start, end, phrase)."""
    spans: list[tuple[int, int, str]] = []
    for phrase in sorted(set(phrases), key=len, reverse=True):
        normalized_phrase = normalize_for_matching(phrase)
        if not normalized_phrase:
            continue
        pattern = _ascii_bounded_pattern(normalized_phrase)
        for match in pattern.finditer(text):
            start, end = match.span()
            if any(
                not (end <= existing_start or start >= existing_end)
                for existing_start, existing_end, _ in spans
            ):
                continue
            spans.append((start, end, normalized_phrase))
    return spans


def _pattern_matches(
    text: str, patterns: Sequence[re.Pattern[str]]
) -> list[tuple[int, int]]:
    spans: list[tuple[int, int]] = []
    for pattern in patterns:
        for match in pattern.finditer(text):
            spans.append(match.span())
    return spans


def _mask_spans(text: str, spans: Sequence[tuple[int, int]]) -> str:
    if not spans:
        return text
    chars = list(text)
    for start, end in spans:
        for index in range(max(0, start), min(len(chars), end)):
            chars[index] = " "
    return "".join(chars)


@lru_cache(maxsize=4)
def load_location_aliases(
    aliases_path: Path = DEFAULT_ALIASES_PATH,
) -> Mapping[str, tuple[str, str]]:
    """Load normalized alias -> ``(node_id, canonical_alias_key)`` mapping."""
    if not aliases_path.is_file():
        return {}
    payload: Any = json.loads(aliases_path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        return {}
    raw_aliases = payload.get("aliases")
    if not isinstance(raw_aliases, dict):
        return {}
    result: dict[str, tuple[str, str]] = {}
    for raw_alias, raw_node in raw_aliases.items():
        alias_key = str(raw_alias).strip()
        node_id = str(raw_node).strip()
        if not alias_key or not node_id:
            continue
        normalized_alias = normalize_for_matching(alias_key)
        if normalized_alias:
            result.setdefault(normalized_alias, (node_id, alias_key))
    return result


def _is_symptom_negated(text: str, start: int, end: int) -> bool:
    prefix = text[max(0, start - 24) : start]
    suffix = text[end : end + 32]
    if SYMPTOM_NEGATION_PREFIX_RE.search(prefix) is not None:
        return True
    return SYMPTOM_NEGATION_SUFFIX_RE.match(suffix) is not None


def _extract_symptoms(text: str) -> tuple[list[str], list[str]]:
    selected: list[str] = []
    errors: list[str] = []
    for code in SYMPTOM_CODES:
        positive = False
        negated = False
        for start, end, _phrase in _find_phrase_spans(text, SYMPTOM_KEYWORDS[code]):
            if _is_symptom_negated(text, start, end):
                negated = True
            else:
                positive = True
        if positive:
            selected.append(code)
            if negated:
                errors.append(f"conflict:symptom:{code}")
    return selected, errors


def _extract_consciousness(text: str) -> tuple[Consciousness, list[str]]:
    errors: list[str] = []
    working = text
    negated_unconscious_spans = _pattern_matches(
        working, NEGATED_UNCONSCIOUS_PATTERNS
    )
    conscious_cue = bool(negated_unconscious_spans)
    working = _mask_spans(working, negated_unconscious_spans)

    negated_conscious_spans = _pattern_matches(
        working, NEGATED_CONSCIOUS_PATTERNS
    )
    unconscious_cue = bool(negated_conscious_spans)
    working = _mask_spans(working, negated_conscious_spans)

    unconscious_spans = _pattern_matches(working, POSITIVE_UNCONSCIOUS_PATTERNS)
    conscious_spans = _pattern_matches(working, POSITIVE_CONSCIOUS_PATTERNS)
    if unconscious_spans:
        unconscious_cue = True
    if conscious_spans:
        conscious_cue = True

    if unconscious_cue and conscious_cue:
        errors.append("conflict:consciousness")
    if unconscious_cue:
        return Consciousness.UNCONSCIOUS, errors
    if conscious_cue:
        return Consciousness.CONSCIOUS, errors
    return Consciousness.UNKNOWN, errors


def _extract_breathing(text: str) -> tuple[Breathing, list[str]]:
    errors: list[str] = []
    working = text
    normal_cue = False
    difficult_cue = False
    absent_cue = False

    negated_difficult = _pattern_matches(
        working, NEGATED_DIFFICULT_BREATHING_PATTERNS
    )
    if negated_difficult:
        normal_cue = True
        working = _mask_spans(working, negated_difficult)

    negated_normal = _pattern_matches(working, NEGATED_NORMAL_BREATHING_PATTERNS)
    if negated_normal:
        difficult_cue = True
        working = _mask_spans(working, negated_normal)

    absent_spans = _pattern_matches(
        working, POSITIVE_ABSENT_BREATHING_PATTERNS
    )
    if absent_spans:
        absent_cue = True
        working = _mask_spans(working, absent_spans)

    difficult_spans = _pattern_matches(
        working, POSITIVE_DIFFICULT_BREATHING_PATTERNS
    )
    if difficult_spans:
        difficult_cue = True
        working = _mask_spans(working, difficult_spans)

    normal_spans = _pattern_matches(working, POSITIVE_NORMAL_BREATHING_PATTERNS)
    if normal_spans:
        normal_cue = True

    cues = sum(1 for cue in (normal_cue, difficult_cue, absent_cue) if cue)
    if cues > 1:
        errors.append("conflict:breathing")
    if absent_cue:
        return Breathing.ABSENT, errors
    if difficult_cue:
        return Breathing.DIFFICULT, errors
    if normal_cue:
        return Breathing.NORMAL, errors
    return Breathing.UNKNOWN, errors


def _extract_age(text: str) -> tuple[int | None, list[str]]:
    errors: list[str] = []
    values: set[int] = set()
    for pattern in AGE_PATTERNS:
        for match in pattern.finditer(text):
            raw = next(
                (group for group in match.groups() if group is not None), None
            )
            if raw is None:
                continue
            value = int(raw)
            if not 0 <= value <= 120:
                errors.append("invalid_age")
                continue
            values.add(value)
    if len(values) > 1:
        errors.append("conflict:age")
        return None, errors
    if len(values) == 1:
        return next(iter(values)), errors
    return None, errors


def _extract_location(
    text: str, aliases: Mapping[str, tuple[str, str]]
) -> tuple[str | None, str | None, list[str]]:
    matches: list[tuple[int, int, str, str]] = []
    for normalized_alias, (node_id, alias_key) in aliases.items():
        pattern = _ascii_bounded_pattern(normalized_alias)
        match = pattern.search(text)
        if match is not None:
            matches.append((match.start(), match.end(), node_id, alias_key))
    if not matches:
        return None, None, []
    # Longest matched normalized alias wins; deterministic tie-break by text span.
    matches.sort(key=lambda item: (-(item[1] - item[0]), item[0], item[2]))
    _start, _end, node_id, alias_key = matches[0]
    errors: list[str] = []
    distinct_nodes = {item[2] for item in matches}
    if len(distinct_nodes) > 1:
        errors.append("conflict:location")
    return alias_key, node_id, errors


def _has_uncertainty(text: str) -> bool:
    return any(pattern.search(text) is not None for pattern in UNCERTAINTY_PATTERNS)


def extract_fields(
    text: str, *, aliases_path: Path | None = None
) -> ExtractionResult:
    """Deterministically extract structured patient fields from emergency text."""
    normalized = normalize_for_matching(text)
    aliases = load_location_aliases(aliases_path or DEFAULT_ALIASES_PATH)
    location_text, location_node_id, location_errors = _extract_location(
        normalized, aliases
    )
    symptoms, symptom_errors = _extract_symptoms(normalized)
    consciousness, consciousness_errors = _extract_consciousness(normalized)
    breathing, breathing_errors = _extract_breathing(normalized)
    age_years, age_errors = _extract_age(normalized)
    errors: list[str] = []
    for error in (
        location_errors
        + symptom_errors
        + consciousness_errors
        + breathing_errors
        + age_errors
    ):
        if error not in errors:
            errors.append(error)
    fields = PatientFields(
        location_text=location_text,
        location_node_id=location_node_id,
        reported_symptoms=symptoms,
        age_years=age_years,
        consciousness=consciousness,
        breathing=breathing,
        extraction_method=ExtractionMethod.REGEX,
        confidence=None,
    )
    return ExtractionResult(
        fields=fields,
        raw_output={"uncertainty_detected": _has_uncertainty(normalized)},
        errors=errors,
    )


def extract(text: str) -> ExtractionResult:
    """Module-level convenience wrapper matching the regex extractor API."""
    return extract_fields(text)


class RegexExtractor:
    """Deterministic regex extractor implementing the shared Extractor protocol."""

    def __init__(self, *, aliases_path: Path | None = None) -> None:
        self._aliases_path = aliases_path or DEFAULT_ALIASES_PATH

    def extract(self, text: str) -> ExtractionResult:
        """Extract structured fields using normalized keyword and alias maps."""
        return extract_fields(text, aliases_path=self._aliases_path)


__all__ = [
    "AGE_PATTERNS",
    "DEFAULT_ALIASES_PATH",
    "NEGATED_CONSCIOUS_PATTERNS",
    "NEGATED_DIFFICULT_BREATHING_PATTERNS",
    "NEGATED_NORMAL_BREATHING_PATTERNS",
    "NEGATED_UNCONSCIOUS_PATTERNS",
    "POSITIVE_ABSENT_BREATHING_PATTERNS",
    "POSITIVE_CONSCIOUS_PATTERNS",
    "POSITIVE_DIFFICULT_BREATHING_PATTERNS",
    "POSITIVE_NORMAL_BREATHING_PATTERNS",
    "POSITIVE_UNCONSCIOUS_PATTERNS",
    "SYMPTOM_CODES",
    "SYMPTOM_KEYWORDS",
    "SYMPTOM_NEGATION_PREFIX_RE",
    "SYMPTOM_NEGATION_SUFFIX_RE",
    "UNCERTAINTY_PATTERNS",
    "Breathing",
    "Consciousness",
    "RegexExtractor",
    "_find_phrase_spans",
    "_mask_spans",
    "_pattern_matches",
    "extract",
    "extract_fields",
    "load_location_aliases",
]
