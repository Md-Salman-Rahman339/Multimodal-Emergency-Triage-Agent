"""Multilingual deterministic emergency keyword maps and phrase matchers.

All matching is performed on text normalized by
``triage.nlp.normalize.normalize_for_matching`` so Bangla digits, Unicode forms,
case, punctuation spacing, and abbreviations are canonical before matching.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path

from triage.core.enums import Breathing, Consciousness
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
    r"নেই|নাই|না|নয়|নয়|নি)\b",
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
    "_find_phrase_spans",
    "_mask_spans",
    "_pattern_matches",
]
