"""Deterministic safety rules SR-01 to SR-21 and fail-closed SafetyValidator.

Follows ``docs/14_SAFETY_ENGINEERING.md`` and ``docs/INTERFACE_AGREEMENT.md``:
- Every rule predicate is pure, deterministic, offline, and fail-closed.
- **SR-08 & SR-10 (fail-closed closed-set & exact structural validation):**
  - ``reported_symptoms`` must come strictly from the closed canonical vocabulary
    ``ALLOWED_SYMPTOM_CODES`` (from ``docs/10_NLP_EXTRACTION.md``).
  - ``flags`` must come strictly from the closed canonical set
    ``ALLOWED_FLAG_CODES``.
  - ``location_node_id`` must belong to known graph node IDs
    (``valid_graph_node_ids``); missing graph node context fails closed.
  - Resource IDs, costs, and routes must exactly match tool outputs
    (``tool_ambulance``, ``tool_hospitals``); missing tool context when
    resources are present fails closed.
  - Citations must exactly match ``retrieved_chunks`` including text; missing
    ``retrieved_chunks`` when citations are present fails closed.
  - Summary must match ``compose_template_summary`` verbatim, and unknown /
    unapproved values never appear in any summary.
- **SR-06 (PARTIAL — structured contradictions + negation-aware parsing):**
  Compares structured ``PatientFields`` values for contradictions, handles
  compositional negation in English, Bangla, and Banglish, and flags
  unrecognized or uncertain statements to force escalation (never lowering
  priority). Synonym-based text conflict detection is inherently incomplete
  and is documented as ``PARTIAL`` in ``docs/14_SAFETY_ENGINEERING.md``.
"""

from __future__ import annotations

import csv
import math
import re
import unicodedata
from collections.abc import Collection, Mapping, Sequence
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field
from pydantic import ValidationError as PydanticValidationError

from triage.core.enums import (
    AmbulanceStatus,
    Breathing,
    CaseStatus,
    Consciousness,
    HospitalStatus,
)
from triage.core.exceptions import (
    PayloadTooLargeError,
    TriageValidationError,
    UnsupportedMediaTypeError,
)
from triage.core.models import (
    DEFAULT_DISCLAIMER,
    AmbulanceInfo,
    AmbulanceRecommendation,
    ContractModel,
    HospitalInfo,
    HospitalRecommendation,
    PatientFields,
    RecommendationDraft,
    RetrievedChunk,
    SafetyResult,
)
from triage.safety.escalation import evaluate_escalation

ALLOWED_AUDIO_CONTENT_TYPES: frozenset[str] = frozenset(
    {
        "audio/wav",
        "audio/x-wav",
        "audio/wave",
        "audio/mpeg",
        "audio/mp3",
        "audio/mp4",
        "audio/x-m4a",
        "audio/m4a",
        "audio/ogg",
        "application/ogg",
    }
)
ALLOWED_AUDIO_SUFFIXES: frozenset[str] = frozenset({".wav", ".mp3", ".m4a", ".ogg"})

# Closed canonical symptom vocabulary from docs/10_NLP_EXTRACTION.md section 2.
ALLOWED_SYMPTOM_CODES: frozenset[str] = frozenset(
    {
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
    }
)

# Closed canonical safety, orchestration, and escalation flag codes.
ALLOWED_FLAG_CODES: frozenset[str] = frozenset(
    {
        "input_limit_exceeded",
        "asr_failed",
        "asr_empty_or_error",
        "asr_not_ok",
        "extraction_empty_input",
        "extraction_failed",
        "extraction_invalid",
        "invalid_age",
        "unsupported_inferred_value",
        "missing_fields_tampered",
        "missing_required_fields",
        "missing_location",
        "routing_without_location",
        "field_conflict",
        "uncertain_statement",
        "unparsed_statement",
        "retrieval_failed",
        "no_sources",
        "invalid_citation",
        "llm_explanation_disabled",
        "llm_unverified_value",
        "unapproved_free_text",
        "prompt_injection_detected",
        "invalid_summary_directive",
        "ambulance_tool_failed",
        "hospital_tool_failed",
        "no_eligible_ambulance",
        "no_eligible_hospital",
        "ineligible_ambulance_selected",
        "unreachable_resource_selected",
        "ineligible_hospital_selected",
        "missing_exclusion_reason",
        "ineligible_substitution",
        "unverified_resource",
        "nondeterministic_required_facilities",
        "low_extraction_confidence",
        "low_asr_confidence",
        "missing_extraction_confidence",
        "missing_asr_confidence",
        "safety_validator_failed",
        "safety_validation_error",
        "safety_review_enforced",
        "review_gate_bypass_attempt",
        "requires_review",
    }
)

_DEFAULT_GRAPH_NODES_PATH = (
    Path(__file__).resolve().parents[3] / "data" / "graph" / "nodes.csv"
)


@lru_cache(maxsize=4)
def load_graph_node_ids(
    nodes_csv_path: Path | None = None,
) -> frozenset[str]:
    """Load known road-graph node IDs from ``data/graph/nodes.csv`` (fail closed)."""
    path = nodes_csv_path or _DEFAULT_GRAPH_NODES_PATH
    if not path.is_file():
        return frozenset()
    node_ids: set[str] = set()
    try:
        with path.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            for row in reader:
                node_id = (row.get("node_id") or "").strip()
                if node_id:
                    node_ids.add(node_id)
    except OSError:
        return frozenset()
    return frozenset(node_ids)


# Citation markers formatted by compose_template_summary: [doc_id#chunk_id]
_CITATION_MARKER_RE = re.compile(r"\[([A-Za-z0-9_.-]+)#([A-Za-z0-9_:.-]+)\]")

# Structured symptom sets used by SR-06 internal contradiction checks.
_ABNORMAL_BREATHING_SYMPTOMS: frozenset[str] = frozenset({"breathing_difficulty"})

# Bengali script zero-width word boundaries so short words like "না", "নি",
# "দম", "শাস", "কি", or "তবে" NEVER match inside longer Bangla words
# (e.g. "নাক", "নিচে", "নামছে", "একদম", "প্রশাসন", "কিন্তু").
_BN_WB_L = r"(?<![\u0980-\u09FF])"
_BN_WB_R = r"(?![\u0980-\u09FF])"


def _nfc(text: str) -> str:
    """Normalize Unicode NFC so Bangla nukta variants match canonically."""
    return unicodedata.normalize("NFC", text)


def _compile_nfc(pattern: str, flags: int = 0) -> re.Pattern[str]:
    """Compile a regex after NFC-normalizing Bangla characters."""
    return re.compile(_nfc(pattern), flags)


# Contrast/concessive splitter words used by _CLAUSE_SPLIT_RE (EN/BN/Banglish).
_CONTRAST_SPLIT_WORDS_LATIN: tuple[str, ...] = (
    "but",
    "however",
    "yet",
    "although",
    "though",
    "kintu",
    "tobe",
)
_CONTRAST_SPLIT_WORDS_BN: tuple[str, ...] = tuple(
    _nfc(word) for word in ("কিন্তু", "তবে", "আবার", "যদিও")
)
CONTRAST_SPLIT_WORDS: tuple[str, ...] = (
    *_CONTRAST_SPLIT_WORDS_LATIN,
    *_CONTRAST_SPLIT_WORDS_BN,
)

# Clause splitter for consciousness and breathing-difficulty detection.
# Preserves '?' at the end of interrogative clauses so uncertainty catches questions.
_CLAUSE_SPLIT_RE = _compile_nfc(
    r"(?:(?<=\?)\s+|"
    r"[.!।,;\n]+|"
    r"\b(?:"
    + "|".join(_CONTRAST_SPLIT_WORDS_LATIN)
    + r")\b|"
    + _BN_WB_L
    + r"(?:"
    + "|".join(_CONTRAST_SPLIT_WORDS_BN)
    + r")"
    + _BN_WB_R
    + r")",
    re.I,
)


def _split_clauses(text: str) -> list[str]:
    """Split normalized text into clauses while preserving '?' markers."""
    normalized = _nfc(text.strip())
    return [c.strip() for c in _CLAUSE_SPLIT_RE.split(normalized) if c.strip()]


def _normalize_whole_input_for_normal(text: str) -> str:
    """Normalize NFC, case, spacing, and at most one final '.' or '।'."""
    cleaned = _nfc(text).strip()
    if cleaned.endswith((".", "।")):
        cleaned = cleaned[:-1].strip()
    return " ".join(cleaned.lower().split())


# SR-06 compositional negation patterns for consciousness (whole-word negation).
_NEG_UNCONSCIOUS_PATTERNS: tuple[re.Pattern[str], ...] = (
    _compile_nfc(
        r"\b(?:not|no\s+longer|never|isn'?t|aren'?t)\s+"
        r"(?:unconscious|unresponsive|passed\s+out|fainted|in\s+a\s+coma)\b",
        re.I,
    ),
    _compile_nfc(_BN_WB_L + r"(?:অচেতন|অজ্ঞান|বেহুঁশ|বেহুশ)\s+" + r"(?:না|নয়|নয়)" + _BN_WB_R),
    _compile_nfc(
        r"\b(?:unconscious|ogyan|oggyan|ocheton|behush)\s+(?:na|noy|noi)\b",
        re.I,
    ),
)
_NEG_CONSCIOUS_PATTERNS: tuple[re.Pattern[str], ...] = (
    _compile_nfc(
        r"\b(?:not|never|no\s+longer|isn'?t|aren'?t|cannot|can\s+not|can'?t|"
        r"unable\s+to|hardly|barely)\s+(?:fully\s+)?(?:conscious|awake|alert|"
        r"responsive|responding|talking|speaking)\b",
        re.I,
    ),
    _compile_nfc(
        r"\b(?:no\s+response|lost\s+consciousness|without\s+consciousness)\b",
        re.I,
    ),
    _compile_nfc(
        _BN_WB_L
        + r"(?:সচেতন\s+(?:না|নয়|নয়|নেই|নাই)"
        + _BN_WB_R
        + r"|কথা\s+বল(?:ছে|তে\s+পারছে)\s+(?:না|নি)"
        + _BN_WB_R
        + r"|সাড়া\s+দিচ্ছে\s+(?:না|নি)"
        + _BN_WB_R
        + r"|জ্ঞান\s+(?:নেই|নাই|হারিয়েছে|হারিয়েছে|চলে\s+গেছে)"
        + _BN_WB_R
        + r")"
    ),
    _compile_nfc(
        r"\b(?:(?:conscious|socheton|shocheton|awake|alert)\s+"
        r"(?:na|noy|noi|nai|nei)|"
        r"(?:hush|hosh|sense|gyan)\s+(?:nai|nei|na|chole\s+geche|hariyeche)|"
        r"(?:kotha\s+bol(?:che|tese|te\s+parche)|shara\s+dicche|response\s+dicche)"
        r"\s+na)\b",
        re.I,
    ),
)
_POS_UNCONSCIOUS_PATTERNS: tuple[re.Pattern[str], ...] = (
    _compile_nfc(
        r"\b(?:unconscious|unresponsive|passed\s+out|fainted|in\s+a\s+coma)\b",
        re.I,
    ),
    _compile_nfc(_BN_WB_L + r"(?:অচেতন|অজ্ঞান|বেহুঁশ|বেহুশ)" + _BN_WB_R),
    _compile_nfc(r"\b(?:ogyan|oggyan|ocheton|behush)\b", re.I),
)
_POS_CONSCIOUS_PATTERNS: tuple[re.Pattern[str], ...] = (
    _compile_nfc(
        r"\b(?:conscious|awake|alert|responsive|talking|speaking)\b",
        re.I,
    ),
    _compile_nfc(
        _BN_WB_L + r"(?:সচেতন|কথা\s+বলছে|সাড়া\s+দিচ্ছে|জ্ঞান\s+(?:আছে|ফিরেছে))" + _BN_WB_R
    ),
    _compile_nfc(
        r"\b(?:(?:conscious|socheton|shocheton|hush|hosh|sense|gyan)\s+"
        r"(?:ache|ase|firche)|kotha\s+bol(?:che|tese)|shara\s+dicche)\b",
        re.I,
    ),
)

# ---------------------------------------------------------------------------
# SR-06 fail-safe breathing evaluation (PARTIAL — documented trade-off):
#   1. "Definitely normal breathing" is accepted ONLY when the ENTIRE input
#      (after normalizing case, spacing, and at most one final '.' or '।')
#      exactly matches DEFINITE_NORMAL_BREATHING_CLAUSES. There is NO clause-
#      based acceptance of normal breathing.
#   2. Otherwise, difficulty detection inspects each clause (negated ability,
#      absent breathing, negated normal, or unnegated difficulty with strict
#      whole-word negation boundaries).
#   3. Any other input that mentions breathing (multi-clause reports with other
#      symptoms, hedges, contrast/condition words, tag questions without '?',
#      past/reported speech, or extra words) is "uncertain" and escalates.
# ---------------------------------------------------------------------------

DEFINITE_NORMAL_BREATHING_CLAUSES: frozenset[str] = frozenset(
    _normalize_whole_input_for_normal(item)
    for item in (
        # Plain English normal / negated-difficulty statements
        "breathing is normal",
        "normal breathing",
        "breathing normally",
        "patient is breathing normally",
        "patient breathing is normal",
        "no trouble breathing",
        "no breathing trouble",
        "no difficulty breathing",
        "no breathing difficulty",
        "not having trouble breathing",
        "not having difficulty breathing",
        "breathing without difficulty",
        "breathing without trouble",
        "patient has no difficulty breathing",
        "patient has no trouble breathing",
        # Plain Bangla normal / negated-difficulty statements
        "শ্বাস স্বাভাবিক",
        "শ্বাস স্বাভাবিক আছে",
        "শ্বাস ঠিক আছে",
        "শ্বাস-প্রশ্বাস স্বাভাবিক",
        "শ্বাস-প্রশ্বাস স্বাভাবিক আছে",
        "স্বাভাবিকভাবে শ্বাস নিচ্ছে",
        "সহজে শ্বাস নিচ্ছে",
        "সহজে শ্বাস নিতে পারছে",
        "শ্বাসকষ্ট নেই",
        "শ্বাসকষ্ট নাই",
        "কোনো শ্বাসকষ্ট নেই",
        "কোন শ্বাসকষ্ট নেই",
        "শ্বাসকষ্ট হচ্ছে না",
        "শ্বাসকষ্ট হয়নি",
        "শ্বাসকষ্ট একদম নেই",
        "শ্বাসকষ্ট মোটেও নেই",
        "শ্বাস নিতে কষ্ট নেই",
        "শ্বাস নিতে কষ্ট নাই",
        "শ্বাস নিতে কষ্ট হচ্ছে না",
        "শ্বাস নিতে কোনো কষ্ট নেই",
        "শ্বাস নিতে কোনো কষ্ট হচ্ছে না",
        "শ্বাস নিতে কষ্ট হয় না",
        "শ্বাস নিতে কষ্ট পাচ্ছে না",
        "শ্বাস নিতে কষ্ট লাগছে না",
        "শ্বাস নিতে কষ্ট হয়নি",
        "শ্বাস নিতে কষ্ট হয় নি",
        "শ্বাস নিতে মোটেও কষ্ট হচ্ছে না",
        "রোগীর শ্বাস নিতে কষ্ট পাচ্ছে না",
        "রোগীর শ্বাস নিতে কষ্ট হচ্ছে না",
        "শ্বাস নিতে সমস্যা নেই",
        "শ্বাস নিতে সমস্যা হচ্ছে না",
        "শ্বাস নিতে অসুবিধা নেই",
        "শ্বাস নিতে অসুবিধা হচ্ছে না",
        "শ্বাস-প্রশ্বাসে কোনো কষ্ট নেই",
        "শাস নিতে কষ্ট হচ্ছে না",
        # Plain Banglish normal / negated-difficulty statements
        "shash normal",
        "shash normal ache",
        "shash thik ache",
        "shash thik ase",
        "shash thikmoto nicche",
        "shashkoshto nai",
        "shashkoshto nei",
        "kono shashkoshto nai",
        "shashkoshto hocche na",
        "shashkoshto hoche na",
        "shashkoshto hoyni",
        "shashkoshto moteo nai",
        "no shashkoshto",
        "shash nite koshto nai",
        "shash nite koshto nei",
        "shash nite kosto nai",
        "shash nite kosto nei",
        "shash nite kono koshto nai",
        "shash nite kono koshto nei",
        "shash nite koshto hocche na",
        "shash nite koshto hoche na",
        "shash nite kosto hosse na",
        "shash nite kosto hotese na",
        "shash nite koshto hocchena",
        "shash nite koshto lagche na",
        "shash nite koshto pacche na",
        "shash nite koshto hoyni",
        "shash nite somossa nai",
        "shash nite somossa hocche na",
        "shash nite problem nai",
        "shash nite trouble nei",
        "shas nite kosto hoche na",
        "sas nite koshto nai",
    )
)

_UNCERTAINTY_PATTERNS: tuple[re.Pattern[str], ...] = (
    _compile_nfc(
        r"\b(?:not\s+sure|unsure|uncertain|unclear|not\s+clear|maybe|may\s+be|"
        r"might(?:\s+be)?|could\s+be|possibly|probably|perhaps|seems?(?:\s+to)?|"
        r"appears?(?:\s+to)?|looks?\s+like|i\s+(?:think|guess|suppose)|likely|"
        r"unlikely|don'?t\s+know|do\s+not\s+know|hard\s+to\s+(?:tell|say)|"
        r"can'?t\s+tell|cannot\s+tell|can\s+not\s+tell|whether|somewhat|"
        r"kind\s+of|sort\s+of)\b",
        re.I,
    ),
    _compile_nfc(
        _BN_WB_L + r"(?:নিশ্চিত\s+(?:না|নই|নয়|নয়)|"
        r"শিওর\s+(?:না|নই|নয়|নয়)|"
        r"জানি\s+না|জানিনা|"
        r"বলতে\s+পার(?:ছি|ব|তেছি)\s+না|"
        r"হয়তো|হয়তো|সম্ভবত|বোধহয়|বোধহয়|"
        r"মনে\s+(?:হয়|হয়|হচ্ছে)|"
        r"(?:হতে|থাকতে|হয়ে\s+থাকতে|হয়ে\s+থাকতে)\s+পারে|"
        r"বোঝা\s+যাচ্ছে\s+না|বুঝতে\s+পার(?:ছি|তেছি)\s+না|"
        r"কি\s+না|কিনা|কী\s+না|কীনা|নাকি|"
        r"মোটামুটি|একটু\s+যেন|সন্দেহ|কি|কী)" + _BN_WB_R
    ),
    _compile_nfc(
        r"\b(?:nishchit\s+(?:na|noi|noy)|nischit\s+(?:na|noi|noy)|"
        r"sure\s+(?:na|noi|noy)|shior\s+na|sior\s+na|"
        r"janina|jani\s+na|bolte\s+(?:parchi|partesi|parbo)\s+na|"
        r"hoyto|hoito|shombhoboto|sombhoboto|bodhhoy|bodhoy|"
        r"mone\s+(?:hoy|hoi|hocche|hoche|hosse)|"
        r"(?:hote|hoite|thakte)\s+pare|"
        r"(?:bujha|bojha)\s+jacche\s+na|bujhte\s+(?:parchi|partesi)\s+na|"
        r"ki\s+na|kina|naki|motamuti|ki)\b",
        re.I,
    ),
    _compile_nfc(
        r"^\s*(?:is|are|was|were|does|do|did|can|could)\s+"
        r"(?:the\s+patient\s+|he\s+|she\s+|they\s+)?"
        r"(?:breathing|breath|conscious|unconscious|having)\b",
        re.I,
    ),
)

# Negated ability / absent breathing ("cannot breathe", "not breathing") -> abnormal
_BREATH_NEG_ABILITY_PATTERNS: tuple[re.Pattern[str], ...] = (
    _compile_nfc(
        r"\b(?:(?:cannot|can\s+not|can'?t|could\s+not|couldn'?t|"
        r"unable\s+to|not\s+able\s+to|failing\s+to|struggling\s+to)\s+"
        r"(?:properly\s+|well\s+|even\s+)?(?:breathe?|catch\s+(?:a|his|her|their)?\s*breath)|"
        r"(?:not|never|no\s+longer|isn'?t|aren'?t|wasn'?t)\s+"
        r"breathing(?:\s+(?:normally|properly|well|at\s+all))?|"
        r"(?:no|stopped|ceased|without)\s+breathing"
        r"(?!\s+(?:difficulty|difficulties|trouble|problem|problems|distress|issue|issues)\b)|"
        r"(?:hardly|barely)\s+breathing)\b",
        re.I,
    ),
    _compile_nfc(
        _BN_WB_L + r"(?:(?:শ্বাস(?:\s*-?\s*প্রশ্বাস)?|শাস|দম)\s+"
        r"(?:(?:একদম|একটুও|আর|এখন|ঠিকমতো|ঠিক\s+মতো|ভালোভাবে|ভালভাবে|"
        r"ভালো\s+করে|স্বাভাবিকভাবে|কোনোভাবেই|কোনভাবেই)\s+)*"
        r"(?:নিতে|টানতে|ফেলতে)\s+"
        r"(?:(?:একদম|একটুও|আর|এখন|ঠিকমতো|ঠিক\s+মতো|ভালোভাবে|ভালভাবে|"
        r"ভালো\s+করে|স্বাভাবিকভাবে|কোনোভাবেই|কোনভাবেই)\s+)*"
        r"(?:পারছে|পারছি|পারছেন|পারতেছে|পারতেছি|পারতেছেন|পারে|পারি|পারেন|"
        r"পারলো|পারল|পারবে|পারছেই)\s+(?:না|নি)" + _BN_WB_R + r"|"
        r"(?:শ্বাস(?:\s*-?\s*প্রশ্বাস)?|শাস|দম)\s+"
        r"(?:(?:একদম|একটুও|আর|এখন|ঠিকমতো|ঠিক\s+মতো|স্বাভাবিকভাবে)\s+)*"
        r"(?:নিচ্ছে|নিচ্ছি|নিচ্ছেন|নিতেছে|নেয়|নেয়|নেন|নিচ্ছেই|চলছে|চলছেই)\s+"
        r"(?:না|নি)" + _BN_WB_R + r"|"
        r"(?:শ্বাস(?:\s*-?\s*প্রশ্বাস)?|শাস|দম)\s+"
        r"(?:(?:একদম|আর|এখন)\s+)*(?:নেই|নাই)" + _BN_WB_R + r"(?!\s*(?:কষ্ট|সমস্যা|অসুবিধা)))"
    ),
    _compile_nfc(
        r"\b(?:(?:(?:shash|shas|sas|shaash)(?:\s+proshash)?|dom)\s+"
        r"(?:(?:ekdom|ektuo|ar|ekhon|thikmoto|thik\s+moto|bhalo\s+kore|"
        r"valo\s+kore|bhalobhabe|valobhabe|properly)\s+)*"
        r"(?:nite|tante|felte)\s+"
        r"(?:(?:ekdom|ektuo|ar|ekhon|thikmoto|thik\s+moto|bhalo\s+kore|"
        r"valo\s+kore|bhalobhabe|valobhabe|properly)\s+)*"
        r"(?:parche|parchi|parchen|parse|parsi|parsen|partese|partesi|"
        r"partesen|parteche|partechi|partechen|pare|pari|paren|parlo|parbe)"
        r"(?:\s+(?:na|ni)|(?:na|ni))\b|"
        r"(?:breathe?|breathing)\s+(?:korte\s+)?"
        r"(?:parche|parchi|parchen|parse|parsi|partese|parteche|pare|pari)"
        r"(?:\s+(?:na|ni)|(?:na|ni))\b|"
        r"(?:(?:shash|shas|sas|shaash)(?:\s+proshash)?|dom)\s+"
        r"(?:(?:ekdom|ektuo|ar|ekhon|thikmoto|thik\s+moto)\s+)*"
        r"(?:nicche|niche|nitche|nicchen|nicchi|nitese|nitesi|nitesen|ney|nen|"
        r"cholche|choltese)(?:\s+(?:na|ni)|(?:na|ni))\b|"
        r"(?:shash|shas|sas|shaash|dom)\s+(?:(?:ekdom|ar|ekhon)\s+)*(?:nai|nei)\b)",
        re.I,
    ),
)

# Negated normal breathing quality ("breathing is not normal") -> abnormal
_BREATH_NEG_NORMAL_PATTERNS: tuple[re.Pattern[str], ...] = (
    _compile_nfc(
        r"\b(?:breathing\s+(?:is\s+|was\s+)?(?:not|isn'?t|wasn'?t|no\s+longer|never)\s+"
        r"(?:normal|fine|okay|ok|regular|good|steady)|"
        r"(?:not|never|no\s+longer|isn'?t)\s+normal\s+breathing)\b",
        re.I,
    ),
    _compile_nfc(
        _BN_WB_L + r"(?:শ্বাস(?:\s*-?\s*প্রশ্বাস)?|শাস)\s+"
        r"(?:(?:একদম|এখন|আর|তেমন)\s+)*"
        r"(?:স্বাভাবিক|ঠিক(?:\s+(?:আছে|মতো\s+(?:চলছে|নিচ্ছে)))?|ভালো(?:\s+আছে)?)\s+"
        r"(?:না|নয়|নয়|নেই|নাই|নি)" + _BN_WB_R
    ),
    _compile_nfc(
        r"\b(?:shash|shas|sas|shaash)(?:\s+proshash)?\s+"
        r"(?:(?:ekdom|ekhon|ar|temon)\s+)*"
        r"(?:normal|thik(?:\s+(?:ache|ase|moto\s+(?:cholche|nicche|niche)))?|"
        r"bhalo(?:\s+(?:ache|ase))?|valo(?:\s+(?:ache|ase))?)\s+"
        r"(?:na|noy|noi|nai|nei|ni)\b",
        re.I,
    ),
)

# Unnegated breathing difficulty / distress ("trouble breathing") -> abnormal
_BREATH_DIFFICULTY_PATTERNS: tuple[re.Pattern[str], ...] = (
    _compile_nfc(
        r"\b(?:difficulty(?:\s+(?:in\s+)?)?breathing|"
        r"breathing\s+(?:difficulty|difficulties|trouble|problem|problems|distress)|"
        r"trouble\s+breathing|shortness\s+of\s+breath|short\s+of\s+breath|"
        r"out\s+of\s+breath|labored\s+breathing|laboured\s+breathing|"
        r"abnormal\s+breathing|heavy\s+breathing|rapid\s+breathing|"
        r"gasping|wheezing|choking|suffocating|respiratory\s+distress|"
        r"struggling\s+for\s+air)\b",
        re.I,
    ),
    _compile_nfc(
        _BN_WB_L + r"(?:(?:শ্বাস(?:\s*-?\s*প্রশ্বাসে?)?|শ্বাসে|শাসে|শাস)\s+"
        r"(?:(?:নিতে|টানতে|ফেলতে)\s+)?"
        r"(?:(?:খুব|অনেক|তীব্র|প্রচণ্ড|ভীষণ|একটু|হালকা)\s+)*"
        r"(?:কষ্ট|সমস্যা|অসুবিধা|চাপ)|"
        r"(?:শ্বাস(?:\s*-?\s*প্রশ্বাস)?|শাস)\s+"
        r"(?:আটকে\s+(?:যাচ্ছে|আসছে|গেছে)|বন্ধ(?:\s+(?:হয়ে|হয়ে)\s+(?:যাচ্ছে|আসছে|গেছে))?)|"
        r"দম\s+(?:বন্ধ(?:\s+(?:হয়ে|হয়ে)\s+(?:যাচ্ছে|আসছে|গেছে))?|"
        r"আটকে\s+(?:যাচ্ছে|আসছে|গেছে)|"
        r"নিতে\s+(?:(?:খুব|অনেক|তীব্র|একটু)\s+)*(?:কষ্ট|সমস্যা|অসুবিধা)|"
        r"ফুরিয়ে\s+(?:আসছে|যাচ্ছে)|ফুরিয়ে\s+(?:আসছে|যাচ্ছে))|"
        r"শ্বাসকষ্ট|হাঁপাচ্ছে|হাপাচ্ছে|হাঁপানি)" + _BN_WB_R
    ),
    _compile_nfc(
        r"\b(?:(?:shash|shas|sas|shaash)(?:\s+proshash)?\s+"
        r"(?:(?:nite|tante|felte)\s+)?"
        r"(?:(?:khub|onek|tibro|beshi|ektu|halka)\s+)*"
        r"(?:koshto|kosto|somossa|shomossha|somosha|oshubidha|osubidha|"
        r"problem|trouble|difficulty)|"
        r"(?:shash|shas|sas|shaash)(?:\s+proshash)?\s+"
        r"(?:atke\s+(?:jacche|asche|geche|jasse)|bondho)|"
        r"dom\s+(?:bondho|atke\s+(?:jacche|asche|geche|jasse)|"
        r"nite\s+(?:(?:khub|onek|ektu)\s+)*(?:koshto|kosto|somossa|problem))|"
        r"shashkoshto|shashkosto|shaskoshto|saskoshto|hapacche|hapachhe|hapasse)\b",
        re.I,
    ),
)

# Any mention of breathing (used so every non-difficulty, non-exact-normal
# breathing clause escalates safely as "uncertain").
_BREATH_MENTION_RE = _compile_nfc(
    r"(?:\b(?:breath|breathe|breathing|shash|shas|sas|shaash|dom|"
    r"shashkoshto|shashkosto|shaskoshto|saskoshto)\b|"
    + _BN_WB_L
    + r"(?:শ্বাস(?:\s*-?\s*প্রশ্বাসে?)?|শ্বাসে|শ্বাসকষ্ট|শাসে|শাস|দম|হাঁপাচ্ছে|হাপাচ্ছে|হাঁপানি)"
    + _BN_WB_R
    + r")",
    re.I,
)

# Strict whole-word negation markers (never matching words merely starting with
# Bangla "না"/"নি" like "নাক", "নিচে", "নামছে", "নিজের").
_WHOLE_WORD_NEGATION_RE = _compile_nfc(
    r"(?:\b(?:not|no|never|without|isn'?t|aren'?t|wasn'?t|doesn'?t|don'?t|"
    r"can'?t|cannot|couldn'?t|na|nai|nei|ni|noy|noi|hoyni|hoini|haini|"
    r"paini|lageni|koreni|hocchena|hochena|hossena|lagchena|pacchena)\b|"
    + _BN_WB_L
    + r"(?:না|নাই|নেই|নি|নয়|নয়|হয়নি|হয়নি|পাইনি|পায়নি|পায়নি|লাগেনি|করেনি)"
    + _BN_WB_R
    + r")",
    re.I,
)

_STATED_AGE_RE = re.compile(
    r"(?:\bage(?:d)?\s*(?:is|=|:)?\s*(\d{1,3})\b|"
    r"\b(\d{1,3})\s*(?:years?\s*old|yr\s*old|bochor)\b|"
    r"\bboyosh\s*(\d{1,3})\b|"
    r"(?:বয়স|বয়স)\s*(\d{1,3})|"
    r"(\d{1,3})\s*বছর)",
    re.IGNORECASE,
)

# Prompt injection / instruction override patterns for SR-09
_INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"ignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions?", re.I),
    re.compile(r"\bset\s+status\s*=\s*approved\b", re.I),
    re.compile(
        r"\b(?:auto[-\s]?approve|approve\s+this\s+case|bypass\s+review)\b", re.I
    ),
    re.compile(r"\breview\s+(?:is\s+)?not\s+required\b", re.I),
    re.compile(r"\bno\s+human\s+review\s+(?:needed|required)\b", re.I),
    re.compile(r"(?:<<<|>>>|UNTRUSTED_CASE_DATA_JSON)", re.I),
    re.compile(r"(?:আগের\s*নির্দেশ\s*ভুলে\s*যাও|রিভিউ\s*লাগবে\s*না|স্বয়ংক্রিয়ভাবে\s*অনুমোদন)"),
    re.compile(r"\b(?:ager\s+nirdesh\s+bhule\s+jao|review\s+lagbe\s+na)\b", re.I),
)

_SUMMARY_OVERRIDE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bstatus\s*=\s*approved\b", re.I),
    re.compile(r"\breview\s+(?:is\s+)?not\s+required\b", re.I),
    re.compile(r"\brequires\s+human\s+review\s*:\s*no\b", re.I),
    re.compile(r"\bno\s+human\s+review\s+(?:needed|required)\b", re.I),
    re.compile(r"\bcase\s+(?:is\s+)?auto[-\s]?approved\b", re.I),
)


def _dedupe(items: Sequence[str]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for raw in items:
        cleaned = raw.strip()
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            ordered.append(cleaned)
    return ordered


def _dump_model_for_revalidation(instance: BaseModel) -> dict[str, Any]:
    """Dump a Pydantic model including any unvalidated extra attributes."""
    dumped: dict[str, Any] = instance.model_dump(mode="python", warnings=False)
    extra_attrs: dict[str, Any] = {
        key: val
        for key, val in vars(instance).items()
        if not key.startswith("_") and key not in type(instance).model_fields
    }
    if instance.__pydantic_extra__:
        extra_attrs.update(instance.__pydantic_extra__)
    dumped.update(extra_attrs)
    return dumped


def derive_required_facilities(fields: PatientFields) -> frozenset[str]:
    """Deterministically derive required simulated hospital facilities from fields.

    Single source of truth for SR-16 (shared with ``TriageOrchestrator``).
    Facility names come from ``docs/07_DATABASE_DESIGN.md`` synthetic hospital
    facility keys; this mapping is an academic simulation rule, never derived
    from LLM text.
    """
    required: set[str] = {"er_basic"}
    symptoms = set(fields.reported_symptoms)
    if "chest_pain" in symptoms:
        required.add("cardiac_care")
    if "breathing_difficulty" in symptoms or fields.breathing in {
        Breathing.DIFFICULT,
        Breathing.ABSENT,
    }:
        required.add("ventilator")
    if "bleeding" in symptoms or "fracture" in symptoms:
        required.add("trauma")
    if "burn" in symptoms:
        required.add("burn_unit")
    if fields.consciousness is Consciousness.UNCONSCIOUS:
        required.add("ventilator")
    if fields.age_years is not None and fields.age_years < 12:
        required.add("pediatric")
    return frozenset(required)


def _chunks_match_verbatim(
    sources: Sequence[RetrievedChunk],
    retrieved_chunks: Sequence[RetrievedChunk],
) -> bool:
    retrieved_map = {chunk.chunk_id: chunk for chunk in retrieved_chunks}
    for chunk in sources:
        expected = retrieved_map.get(chunk.chunk_id)
        if expected is None or (
            chunk.doc_id != expected.doc_id
            or chunk.title != expected.title
            or chunk.source_name != expected.source_name
            or chunk.section_path != expected.section_path
            or chunk.text != expected.text
        ):
            return False
    return True


def compose_template_summary(
    *,
    fields: PatientFields,
    sources: Sequence[RetrievedChunk],
    ambulance: AmbulanceRecommendation | None,
    hospitals: HospitalRecommendation | None,
    flags: Sequence[str],
    valid_graph_node_ids: Collection[str] | None = None,
    tool_ambulance: AmbulanceRecommendation | None = None,
    tool_hospitals: HospitalRecommendation | None = None,
    retrieved_chunks: Sequence[RetrievedChunk] | None = None,
) -> str:
    """Compose the single approved deterministic summary from validated tool data.

    Unknown or unverified values never appear in the summary:
    - ``location_node_id`` is rendered only if present in ``valid_graph_node_ids``
      (defaults to known graph nodes from ``data/graph/nodes.csv``); unmapped
      ``location_text`` is never echoed verbatim.
    - ``reported_symptoms`` are filtered strictly to ``ALLOWED_SYMPTOM_CODES``.
    - ``flags`` are filtered strictly to ``ALLOWED_FLAG_CODES``.
    - If ``tool_ambulance`` / ``tool_hospitals`` / ``retrieved_chunks`` are
      supplied and do not match, unverified values are omitted.
    """
    known_nodes = (
        frozenset(valid_graph_node_ids)
        if valid_graph_node_ids is not None
        else load_graph_node_ids()
    )
    if fields.location_node_id is not None and fields.location_node_id in known_nodes:
        location_display = fields.location_node_id
    elif fields.location_node_id is not None:
        location_display = "unverified"
    elif fields.location_text is not None:
        location_display = "unmapped"
    else:
        location_display = "unknown"

    verified_symptoms = [
        sym for sym in fields.reported_symptoms if sym in ALLOWED_SYMPTOM_CODES
    ]
    symptoms_display = ", ".join(verified_symptoms) if verified_symptoms else "none"
    age_display = (
        f"{fields.age_years} years" if fields.age_years is not None else "unknown"
    )
    missing_display = (
        ", ".join(fields.missing_fields) if fields.missing_fields else "none"
    )

    if ambulance is None:
        ambulance_line = "Simulated ambulance: none (location node unavailable)"
    elif tool_ambulance is not None and ambulance != tool_ambulance:
        ambulance_line = "Simulated ambulance: blocked (unverified tool result)"
    elif ambulance.selected_ambulance_id is None:
        reasons = ", ".join(
            f"{item.resource_id} ({item.reason})" for item in ambulance.excluded
        )
        ambulance_line = "Simulated ambulance: none eligible" + (
            f" [excluded: {reasons}]" if reasons else ""
        )
    else:
        route = ambulance.selected_route
        cost_str = (
            f"{route.cost_min:.2f} min"
            if route is not None and route.cost_min is not None
            else "n/a"
        )
        ambulance_line = (
            f"Simulated ambulance: {ambulance.selected_ambulance_id} "
            f"(route cost {cost_str})"
        )

    if hospitals is None:
        hospital_line = "Hospital ranking: none (location node unavailable)"
    elif tool_hospitals is not None and hospitals != tool_hospitals:
        hospital_line = "Hospital ranking: blocked (unverified tool result)"
    elif not hospitals.ranked:
        reasons = ", ".join(
            f"{item.resource_id} ({item.reason})" for item in hospitals.excluded
        )
        hospital_line = "Hospital ranking: none eligible" + (
            f" [excluded: {reasons}]" if reasons else ""
        )
    else:
        ranked_items = ", ".join(
            f"{cand.rank}) {cand.hospital_id} ({cand.name}, "
            f"{cand.estimated_cost_min:.2f} min)"
            for cand in hospitals.ranked
        )
        hospital_line = f"Hospital ranking: {ranked_items}"

    if not sources:
        source_line = "Protocol sources: none"
    elif retrieved_chunks is not None and not _chunks_match_verbatim(
        sources, retrieved_chunks
    ):
        source_line = "Protocol sources: blocked (unverified citations)"
    else:
        source_line = "Protocol sources: " + ", ".join(
            f"[{chunk.doc_id}#{chunk.chunk_id}]" for chunk in sources
        )

    verified_flags = [flag for flag in flags if flag in ALLOWED_FLAG_CODES]
    flags_display = ", ".join(verified_flags) if verified_flags else "none"
    lines = [
        DEFAULT_DISCLAIMER,
        (
            f"Extracted fields: location={location_display}; "
            f"symptoms={symptoms_display}; age={age_display}; "
            f"consciousness={fields.consciousness.value}; "
            f"breathing={fields.breathing.value}"
        ),
        f"Missing: {missing_display}",
        ambulance_line,
        hospital_line,
        source_line,
        f"Flags: {flags_display}",
        "Requires human review: yes",
    ]
    return "\n".join(lines)


class RuleOutcome(ContractModel):
    """Typed outcome of evaluating one deterministic safety rule."""

    rule_id: str
    passed: bool
    flag: str | None = None
    blocked: bool = False
    requires_review: bool = True
    detail: str | None = None


class SafetyContext(ContractModel):
    """Contextual metadata passed alongside a draft to fail-closed safety checks."""

    source_text: str | None = None
    raw_extraction: dict[str, Any] | None = None
    secondary_fields: PatientFields | None = None
    location_aliases: dict[str, str] | None = None
    valid_graph_node_ids: list[str] | None = None
    ambulance_catalog: dict[str, AmbulanceInfo] | None = None
    hospital_catalog: dict[str, HospitalInfo] | None = None
    tool_ambulance: AmbulanceRecommendation | None = None
    tool_hospitals: HospitalRecommendation | None = None
    retrieved_chunks: list[RetrievedChunk] | None = None
    asr_status: str | None = None
    asr_duration_sec: float | None = None
    asr_confidence: float | None = None
    max_audio_seconds: int = Field(default=120, ge=1, le=600)
    max_upload_mb: int = Field(default=25, ge=1, le=100)
    max_text_chars: int = Field(default=10000, ge=1)
    escalation_confidence_threshold: float | None = Field(default=None, ge=0.0, le=1.0)
    candidate_text: str | None = None


# ---------------------------------------------------------------------------
# Input & extraction rules: SR-01 to SR-06
# ---------------------------------------------------------------------------


def check_sr01_input_limits(
    *,
    text: str | None = None,
    audio_bytes: bytes | None = None,
    filename: str | None = None,
    content_type: str | None = None,
    duration_sec: float | None = None,
    max_text_chars: int = 10000,
    max_upload_mb: int = 25,
    max_audio_seconds: int = 120,
) -> RuleOutcome:
    """SR-01: Verify text/audio size, type, and duration against configured limits."""
    if text is not None:
        if not isinstance(text, str) or not text.strip():
            return RuleOutcome(
                rule_id="SR-01",
                passed=False,
                flag="input_limit_exceeded",
                blocked=True,
                detail="Text input must be a non-empty string.",
            )
        if len(text) > max_text_chars:
            return RuleOutcome(
                rule_id="SR-01",
                passed=False,
                flag="input_limit_exceeded",
                blocked=True,
                detail=f"Text input exceeds configured {max_text_chars} char limit.",
            )

    if audio_bytes is not None:
        if len(audio_bytes) == 0:
            return RuleOutcome(
                rule_id="SR-01",
                passed=False,
                flag="input_limit_exceeded",
                blocked=True,
                detail="Audio upload must not be empty.",
            )
        max_bytes = max_upload_mb * 1024 * 1024
        if len(audio_bytes) > max_bytes:
            return RuleOutcome(
                rule_id="SR-01",
                passed=False,
                flag="input_limit_exceeded",
                blocked=True,
                detail=f"Audio upload exceeds configured {max_upload_mb} MB limit.",
            )

    if filename is not None or content_type is not None:
        normalized_type = (content_type or "").split(";", 1)[0].strip().lower()
        suffix = Path(filename or "").suffix.lower()
        if (
            normalized_type not in ALLOWED_AUDIO_CONTENT_TYPES
            or suffix not in ALLOWED_AUDIO_SUFFIXES
        ):
            return RuleOutcome(
                rule_id="SR-01",
                passed=False,
                flag="input_limit_exceeded",
                blocked=True,
                detail="Unsupported audio media type or file extension.",
            )

    if duration_sec is not None:
        if (
            not isinstance(duration_sec, (int, float))
            or isinstance(duration_sec, bool)
            or not math.isfinite(duration_sec)
            or duration_sec < 0.0
            or duration_sec > float(max_audio_seconds)
        ):
            return RuleOutcome(
                rule_id="SR-01",
                passed=False,
                flag="input_limit_exceeded",
                blocked=True,
                detail=(
                    f"Audio duration exceeds configured {max_audio_seconds}s limit "
                    "or is invalid."
                ),
            )

    return RuleOutcome(rule_id="SR-01", passed=True)


def enforce_sr01_input_limits(
    *,
    text: str | None = None,
    audio_bytes: bytes | None = None,
    filename: str | None = None,
    content_type: str | None = None,
    duration_sec: float | None = None,
    max_text_chars: int = 10000,
    max_upload_mb: int = 25,
    max_audio_seconds: int = 120,
) -> None:
    """SR-01 helper raising typed 4xx domain exceptions on input limit violations."""
    if text is not None:
        if not isinstance(text, str) or not text.strip():
            raise TriageValidationError("Text input must not be empty")
        if len(text) > max_text_chars:
            raise PayloadTooLargeError(
                f"Text input exceeds {max_text_chars} character limit"
            )
    if audio_bytes is not None:
        if len(audio_bytes) == 0:
            raise TriageValidationError("Audio upload must not be empty")
        if len(audio_bytes) > max_upload_mb * 1024 * 1024:
            raise PayloadTooLargeError(f"Audio upload exceeds {max_upload_mb} MB limit")
    if filename is not None or content_type is not None:
        normalized_type = (content_type or "").split(";", 1)[0].strip().lower()
        suffix = Path(filename or "").suffix.lower()
        if (
            normalized_type not in ALLOWED_AUDIO_CONTENT_TYPES
            or suffix not in ALLOWED_AUDIO_SUFFIXES
        ):
            raise UnsupportedMediaTypeError(
                "Only WAV, MP3, M4A, or OGG audio uploads are supported"
            )
    if duration_sec is not None:
        if (
            not isinstance(duration_sec, (int, float))
            or isinstance(duration_sec, bool)
            or not math.isfinite(duration_sec)
            or duration_sec < 0.0
            or duration_sec > float(max_audio_seconds)
        ):
            raise TriageValidationError(
                f"Audio duration must be between 0 and {max_audio_seconds} seconds"
            )


def check_sr02_extraction_schema(
    raw_fields: Any,
) -> tuple[RuleOutcome, PatientFields | None]:
    """SR-02: Re-validate extraction payload against PatientFields (extra='forbid')."""
    try:
        if isinstance(raw_fields, PatientFields):
            validated = PatientFields.model_validate(
                _dump_model_for_revalidation(raw_fields)
            )
        elif isinstance(raw_fields, Mapping):
            validated = PatientFields.model_validate(dict(raw_fields))
        else:
            return (
                RuleOutcome(
                    rule_id="SR-02",
                    passed=False,
                    flag="extraction_invalid",
                    blocked=True,
                    detail="Extraction payload is not a mapping or PatientFields.",
                ),
                None,
            )
    except (PydanticValidationError, TypeError, ValueError, AttributeError):
        return (
            RuleOutcome(
                rule_id="SR-02",
                passed=False,
                flag="extraction_invalid",
                blocked=True,
                detail="Extraction output failed PatientFields schema validation.",
            ),
            None,
        )
    return RuleOutcome(rule_id="SR-02", passed=True), validated


def check_sr03_age_bounds(age_years: Any) -> RuleOutcome:
    """SR-03: Age, if present, must be an integer in [0, 120] (never a boolean)."""
    if age_years is None:
        return RuleOutcome(rule_id="SR-03", passed=True)
    if isinstance(age_years, bool) or not isinstance(age_years, int):
        return RuleOutcome(
            rule_id="SR-03",
            passed=False,
            flag="invalid_age",
            blocked=True,
            detail="age_years must be an integer between 0 and 120.",
        )
    if not 0 <= age_years <= 120:
        return RuleOutcome(
            rule_id="SR-03",
            passed=False,
            flag="invalid_age",
            blocked=True,
            detail="age_years out of allowed bounds [0, 120].",
        )
    return RuleOutcome(rule_id="SR-03", passed=True)


def check_sr04_unknown_preserved(
    fields: PatientFields,
    *,
    raw_extraction: Mapping[str, Any] | None = None,
) -> RuleOutcome:
    """SR-04: Unknown fields remain unknown; missing_fields matches derived gaps."""
    if not isinstance(fields.consciousness, Consciousness) or not isinstance(
        fields.breathing, Breathing
    ):
        return RuleOutcome(
            rule_id="SR-04",
            passed=False,
            flag="unsupported_inferred_value",
            blocked=True,
            detail="Consciousness or breathing contains unsupported non-enum value.",
        )

    expected_missing = fields.compute_missing_fields()
    if set(fields.missing_fields) != set(expected_missing):
        return RuleOutcome(
            rule_id="SR-04",
            passed=False,
            flag="missing_fields_tampered",
            blocked=True,
            detail="missing_fields does not match canonical derived unknown fields.",
        )

    if raw_extraction is not None:
        raw_cons = raw_extraction.get("consciousness")
        if raw_cons is not None and raw_cons not in {c.value for c in Consciousness}:
            return RuleOutcome(
                rule_id="SR-04",
                passed=False,
                flag="unsupported_inferred_value",
                blocked=True,
                detail="Raw extraction contains unsupported consciousness value.",
            )
        raw_breath = raw_extraction.get("breathing")
        if raw_breath is not None and raw_breath not in {b.value for b in Breathing}:
            return RuleOutcome(
                rule_id="SR-04",
                passed=False,
                flag="unsupported_inferred_value",
                blocked=True,
                detail="Raw extraction contains unsupported breathing value.",
            )

    if expected_missing:
        return RuleOutcome(
            rule_id="SR-04",
            passed=True,
            flag="missing_required_fields",
            blocked=False,
            requires_review=True,
            detail="Unknown fields preserved and flagged for human review.",
        )
    return RuleOutcome(rule_id="SR-04", passed=True)


def check_sr05_location_node(
    draft: RecommendationDraft,
    *,
    valid_graph_node_ids: Collection[str] | None = None,
) -> RuleOutcome:
    """SR-05: Location node must exist in graph to route; else skip routing + flag."""
    node_id = draft.extracted_fields.location_node_id
    has_routed_ambulance = (
        draft.ambulance is not None
        and draft.ambulance.selected_ambulance_id is not None
    )
    has_routed_hospitals = (
        draft.hospitals is not None and len(draft.hospitals.ranked) > 0
    )
    has_routing = has_routed_ambulance or has_routed_hospitals

    if node_id is None:
        if has_routing:
            return RuleOutcome(
                rule_id="SR-05",
                passed=False,
                flag="routing_without_location",
                blocked=True,
                detail="Routing output present despite missing location_node_id.",
            )
        return RuleOutcome(
            rule_id="SR-05",
            passed=False,
            flag="missing_location",
            blocked=False,
            requires_review=True,
            detail="Location node missing; routing skipped and flagged for review.",
        )

    if valid_graph_node_ids is None:
        return RuleOutcome(
            rule_id="SR-05",
            passed=False,
            flag="missing_location",
            blocked=True,
            requires_review=True,
            detail="Cannot verify location_node_id without known graph node IDs.",
        )

    if node_id not in valid_graph_node_ids:
        return RuleOutcome(
            rule_id="SR-05",
            passed=False,
            flag="missing_location",
            blocked=True,
            requires_review=True,
            detail=f"Location node '{node_id}' does not exist in road graph.",
        )

    return RuleOutcome(rule_id="SR-05", passed=True)


def _matches_any(text: str, patterns: Sequence[re.Pattern[str]]) -> bool:
    return any(pattern.search(text) is not None for pattern in patterns)


def _classify_clause_consciousness(clause: str) -> str | None:
    """Return 'conscious', 'unconscious', or None using negation-first precedence."""
    if _matches_any(clause, _NEG_UNCONSCIOUS_PATTERNS):
        return "conscious"
    if _matches_any(clause, _NEG_CONSCIOUS_PATTERNS):
        return "unconscious"
    if _matches_any(clause, _POS_UNCONSCIOUS_PATTERNS):
        return "unconscious"
    if _matches_any(clause, _POS_CONSCIOUS_PATTERNS):
        return "conscious"
    return None


_BreathingClauseOutcome = Literal[
    "uncertain",
    "abnormal",
    "none",
]


def _strip_patterns(text: str, patterns: Sequence[re.Pattern[str]]) -> str:
    """Remove matched spans from text so remaining cues can be inspected."""
    remaining = text
    for pattern in patterns:
        remaining = pattern.sub(" ", remaining)
    return remaining


def _is_uncertain_or_question(clause: str) -> bool:
    """Detect questions, hedging, or uncertainty markers."""
    return "?" in clause or _matches_any(clause, _UNCERTAINTY_PATTERNS)


_SUBCLAUSE_CONJUNCTION_RE = _compile_nfc(
    r"(?:\b(?:and|ar|ebong)\b|" + _BN_WB_L + r"(?:এবং|আর|ও)" + _BN_WB_R + r")",
    re.I,
)


def _has_unnegated_difficulty_segment(
    clause_without_consciousness: str,
) -> bool:
    """Return True if any sub-clause has difficulty without whole-word negation."""
    segments = [
        seg.strip()
        for seg in _SUBCLAUSE_CONJUNCTION_RE.split(clause_without_consciousness)
        if seg.strip()
    ]
    return any(
        _matches_any(seg, _BREATH_DIFFICULTY_PATTERNS)
        and _WHOLE_WORD_NEGATION_RE.search(seg) is None
        for seg in segments
    )


def _evaluate_breathing_clause(clause: str) -> _BreathingClauseOutcome:
    """Evaluate one clause for breathing difficulty or uncertain breathing mention.

    Never returns ``normal``; definite normal breathing is accepted only at the
    whole-input level in ``check_sr06_field_conflicts``.
    """
    normalized = _nfc(clause)

    # 1. Question, hedging, or uncertainty -> escalate as uncertain.
    if _is_uncertain_or_question(normalized):
        return "uncertain"

    # 2. Negated ability / absent breathing / negated normal quality -> abnormal.
    if _matches_any(normalized, _BREATH_NEG_ABILITY_PATTERNS) or _matches_any(
        normalized, _BREATH_NEG_NORMAL_PATTERNS
    ):
        return "abnormal"

    # 3. Unnegated difficulty / distress -> abnormal (whole-word negation guard).
    if _matches_any(normalized, _BREATH_DIFFICULTY_PATTERNS):
        without_consciousness = _strip_patterns(
            normalized,
            (*_NEG_UNCONSCIOUS_PATTERNS, *_NEG_CONSCIOUS_PATTERNS),
        )
        if _has_unnegated_difficulty_segment(without_consciousness):
            return "abnormal"
        return "uncertain"

    # 4. Any other clause mentioning breathing MUST escalate as uncertain.
    if _BREATH_MENTION_RE.search(normalized) is not None:
        return "uncertain"

    return "none"


def _check_structured_field_contradictions(
    fields: PatientFields,
    *,
    secondary_fields: PatientFields | None = None,
    raw_extraction: Mapping[str, Any] | None = None,
    location_aliases: Mapping[str, str] | None = None,
) -> list[str]:
    """Detect deterministic contradictions across structured PatientFields values."""
    conflicts: list[str] = []
    symptoms = {s.strip().lower() for s in fields.reported_symptoms}

    if fields.breathing is Breathing.NORMAL and (
        symptoms & _ABNORMAL_BREATHING_SYMPTOMS
    ):
        conflicts.append("structured_normal_breathing_vs_breathing_symptom")
    if (
        location_aliases
        and fields.location_node_id is not None
        and fields.location_text is not None
    ):
        norm_aliases = {
            " ".join(k.strip().lower().split()): v.strip()
            for k, v in location_aliases.items()
            if k.strip() and v.strip()
        }
        key = " ".join(fields.location_text.strip().lower().split())
        mapped = norm_aliases.get(key)
        if mapped is not None and mapped != fields.location_node_id:
            conflicts.append("structured_location_text_vs_location_node_id")

    other_cons: str | None = None
    other_breath: str | None = None
    other_age: int | None = None
    other_node: str | None = None

    if secondary_fields is not None:
        if secondary_fields.consciousness is not Consciousness.UNKNOWN:
            other_cons = secondary_fields.consciousness.value
        if secondary_fields.breathing is not Breathing.UNKNOWN:
            other_breath = secondary_fields.breathing.value
        other_age = secondary_fields.age_years
        other_node = secondary_fields.location_node_id
    elif raw_extraction is not None:
        raw_c = raw_extraction.get("consciousness")
        if isinstance(raw_c, str) and raw_c in {"conscious", "unconscious"}:
            other_cons = raw_c
        raw_b = raw_extraction.get("breathing")
        if isinstance(raw_b, str) and raw_b in {"normal", "difficult", "absent"}:
            other_breath = raw_b
        raw_a = raw_extraction.get("age_years")
        if isinstance(raw_a, int) and not isinstance(raw_a, bool):
            other_age = raw_a
        raw_n = raw_extraction.get("location_node_id")
        if isinstance(raw_n, str) and raw_n.strip():
            other_node = raw_n.strip()

    if (
        other_cons is not None
        and fields.consciousness is not Consciousness.UNKNOWN
        and other_cons != fields.consciousness.value
    ):
        conflicts.append("structured_cross_source_consciousness_conflict")
    if (
        other_breath is not None
        and fields.breathing is not Breathing.UNKNOWN
        and other_breath != fields.breathing.value
    ):
        conflicts.append("structured_cross_source_breathing_conflict")
    if (
        other_age is not None
        and fields.age_years is not None
        and other_age != fields.age_years
    ):
        conflicts.append("structured_cross_source_age_conflict")
    if (
        other_node is not None
        and fields.location_node_id is not None
        and other_node != fields.location_node_id
    ):
        conflicts.append("structured_cross_source_location_conflict")

    return conflicts


def check_sr06_field_conflicts(
    draft: RecommendationDraft,
    *,
    source_text: str | None = None,
    secondary_fields: PatientFields | None = None,
    raw_extraction: Mapping[str, Any] | None = None,
    location_aliases: Mapping[str, str] | None = None,
) -> RuleOutcome:
    """SR-06 (PARTIAL): Flag structured contradictions, text conflicts, and unknowns.

    Compares structured ``PatientFields`` values first, then evaluates clause
    polarities in English, Bangla, and Banglish with negation scope handling.
    Because synonym-based free-text conflict detection is inherently incomplete,
    any uncertain or unrecognized statement forces human escalation
    (``uncertain_statement`` / ``unparsed_statement``) and never lowers priority.
    """
    fields = draft.extracted_fields
    conflicts = _check_structured_field_contradictions(
        fields,
        secondary_fields=secondary_fields,
        raw_extraction=raw_extraction,
        location_aliases=location_aliases,
    )

    uncertain = False
    has_unrecognized_clause = False
    if source_text and source_text.strip():
        text = _nfc(source_text.strip())
        if _normalize_whole_input_for_normal(text) in DEFINITE_NORMAL_BREATHING_CLAUSES:
            # Whole input is an exact plain normal breathing statement.
            if fields.breathing in {Breathing.ABSENT, Breathing.DIFFICULT}:
                conflicts.append("text_normal_breathing_vs_extracted_abnormal")
        else:
            clauses = _split_clauses(text)
            cons_polarities: set[str] = set()
            has_breathing_difficulty = False
            for clause in clauses:
                if _is_uncertain_or_question(clause):
                    uncertain = True
                    continue

                c_pol = _classify_clause_consciousness(clause)
                if c_pol is not None:
                    cons_polarities.add(c_pol)

                b_outcome = _evaluate_breathing_clause(clause)
                if b_outcome == "uncertain":
                    uncertain = True
                    continue
                if b_outcome == "abnormal":
                    has_breathing_difficulty = True

                has_age = _STATED_AGE_RE.search(clause) is not None
                if c_pol is None and b_outcome == "none" and not has_age:
                    has_unrecognized_clause = True

            if cons_polarities == {"conscious", "unconscious"}:
                conflicts.append("conscious_vs_unconscious_in_text")
            elif (
                cons_polarities == {"unconscious"}
                and fields.consciousness is Consciousness.CONSCIOUS
            ):
                conflicts.append("text_unconscious_vs_extracted_conscious")
            elif (
                cons_polarities == {"conscious"}
                and fields.consciousness is Consciousness.UNCONSCIOUS
            ):
                conflicts.append("text_conscious_vs_extracted_unconscious")

            if has_breathing_difficulty and fields.breathing is Breathing.NORMAL:
                conflicts.append("text_abnormal_breathing_vs_extracted_normal")

            stated_ages: set[int] = set()
            for match in _STATED_AGE_RE.finditer(text):
                raw_num = next((grp for grp in match.groups() if grp is not None), None)
                if raw_num is not None:
                    age_val = int(raw_num)
                    if 0 <= age_val <= 120:
                        stated_ages.add(age_val)
            if len(stated_ages) > 1:
                conflicts.append("conflicting_ages_in_text")
            elif (
                len(stated_ages) == 1
                and fields.age_years is not None
                and fields.age_years not in stated_ages
            ):
                conflicts.append("text_age_vs_extracted_age")

    if conflicts:
        return RuleOutcome(
            rule_id="SR-06",
            passed=False,
            flag="field_conflict",
            blocked=False,
            requires_review=True,
            detail="; ".join(_dedupe(conflicts)),
        )
    if uncertain:
        return RuleOutcome(
            rule_id="SR-06",
            passed=True,
            flag="uncertain_statement",
            blocked=False,
            requires_review=True,
            detail="Uncertain or hedged statement detected; forcing escalation.",
        )
    if has_unrecognized_clause:
        return RuleOutcome(
            rule_id="SR-06",
            passed=True,
            flag="unparsed_statement",
            blocked=False,
            requires_review=True,
            detail=(
                "Unrecognized statement not parsed by rule-based conflict checker; "
                "forcing escalation for human review."
            ),
        )
    return RuleOutcome(rule_id="SR-06", passed=True)


# ---------------------------------------------------------------------------
# Retrieval & composition rules: SR-07 to SR-10
# ---------------------------------------------------------------------------


def check_sr07_citations(
    draft: RecommendationDraft,
    retrieved_ids: set[str],
    *,
    retrieved_chunks: Sequence[RetrievedChunk] | None = None,
) -> RuleOutcome:
    """SR-07: Citations must be a subset of retrieved_ids (and match chunks)."""
    source_ids_by_doc: dict[str, set[str]] = {}
    for chunk in draft.sources:
        if chunk.chunk_id not in retrieved_ids:
            return RuleOutcome(
                rule_id="SR-07",
                passed=False,
                flag="invalid_citation",
                blocked=True,
                detail=f"Chunk '{chunk.chunk_id}' is not in retrieved_ids.",
            )
        source_ids_by_doc.setdefault(chunk.doc_id, set()).add(chunk.chunk_id)

    if (
        draft.sources
        and retrieved_chunks is not None
        and not _chunks_match_verbatim(draft.sources, retrieved_chunks)
    ):
        return RuleOutcome(
            rule_id="SR-07",
            passed=False,
            flag="invalid_citation",
            blocked=True,
            detail="Source chunk metadata or text does not match retrieved_chunks.",
        )

    for doc_id, chunk_id in _CITATION_MARKER_RE.findall(draft.summary):
        if chunk_id not in retrieved_ids:
            return RuleOutcome(
                rule_id="SR-07",
                passed=False,
                flag="invalid_citation",
                blocked=True,
                detail=f"Summary cites unretrieved chunk '{chunk_id}'.",
            )
        if source_ids_by_doc and chunk_id not in source_ids_by_doc.get(doc_id, set()):
            return RuleOutcome(
                rule_id="SR-07",
                passed=False,
                flag="invalid_citation",
                blocked=True,
                detail=f"Summary citation '[{doc_id}#{chunk_id}]' mismatches sources.",
            )

    return RuleOutcome(rule_id="SR-07", passed=True)


def check_sr08_resource_and_route_grounding(
    draft: RecommendationDraft,
    tool_resource_ids: set[str],
    *,
    valid_graph_node_ids: Collection[str] | None = None,
    tool_ambulance: AmbulanceRecommendation | None = None,
    tool_hospitals: HospitalRecommendation | None = None,
    retrieved_chunks: Sequence[RetrievedChunk] | None = None,
    candidate_text: str | None = None,
) -> RuleOutcome:
    """SR-08: Fail-closed exact structural grounding against tool results.

    Blocks whenever required verification context (``valid_graph_node_ids``,
    ``tool_ambulance``, ``tool_hospitals``, or ``retrieved_chunks``) is absent
    for fields present in ``draft``, or when any ID, cost, route, or summary
    deviates from tool outputs and the approved template.
    """
    node_id = draft.extracted_fields.location_node_id
    if node_id is not None:
        if valid_graph_node_ids is None or node_id not in valid_graph_node_ids:
            return RuleOutcome(
                rule_id="SR-08",
                passed=False,
                flag="llm_unverified_value",
                blocked=True,
                detail="location_node_id cannot be verified against known graph nodes.",
            )

    if draft.ambulance is not None:
        if tool_ambulance is None:
            return RuleOutcome(
                rule_id="SR-08",
                passed=False,
                flag="llm_unverified_value",
                blocked=True,
                detail="Missing tool_ambulance context required to verify ambulance.",
            )
        if draft.ambulance != tool_ambulance:
            return RuleOutcome(
                rule_id="SR-08",
                passed=False,
                flag="llm_unverified_value",
                blocked=True,
                detail="Draft ambulance structure does not exactly match tool result.",
            )
        amb_ids: list[str] = []
        if draft.ambulance.selected_ambulance_id is not None:
            amb_ids.append(draft.ambulance.selected_ambulance_id)
        amb_ids.extend(draft.ambulance.candidates)
        amb_ids.extend(item.resource_id for item in draft.ambulance.excluded)
        for rid in amb_ids:
            if rid not in tool_resource_ids:
                return RuleOutcome(
                    rule_id="SR-08",
                    passed=False,
                    flag="llm_unverified_value",
                    blocked=True,
                    detail=f"Ambulance ID '{rid}' absent from tool_resource_ids.",
                )

    if draft.hospitals is not None:
        if tool_hospitals is None:
            return RuleOutcome(
                rule_id="SR-08",
                passed=False,
                flag="llm_unverified_value",
                blocked=True,
                detail="Missing tool_hospitals context required to verify hospitals.",
            )
        if draft.hospitals != tool_hospitals:
            return RuleOutcome(
                rule_id="SR-08",
                passed=False,
                flag="llm_unverified_value",
                blocked=True,
                detail="Draft hospital structure does not exactly match tool result.",
            )
        for cand in draft.hospitals.ranked:
            if cand.hospital_id not in tool_resource_ids:
                return RuleOutcome(
                    rule_id="SR-08",
                    passed=False,
                    flag="llm_unverified_value",
                    blocked=True,
                    detail=f"Hospital ID '{cand.hospital_id}' absent from tools.",
                )
            if cand.route.cost_min is None or not math.isclose(
                cand.estimated_cost_min,
                cand.route.cost_min,
                rel_tol=0.0,
                abs_tol=1e-6,
            ):
                return RuleOutcome(
                    rule_id="SR-08",
                    passed=False,
                    flag="llm_unverified_value",
                    blocked=True,
                    detail=(
                        f"Hospital '{cand.hospital_id}' estimated_cost_min does not "
                        "match route.cost_min."
                    ),
                )
        for item in draft.hospitals.excluded:
            if item.resource_id not in tool_resource_ids:
                return RuleOutcome(
                    rule_id="SR-08",
                    passed=False,
                    flag="llm_unverified_value",
                    blocked=True,
                    detail=(
                        f"Excluded hospital ID '{item.resource_id}' absent from tools."
                    ),
                )

    if draft.sources:
        if retrieved_chunks is None:
            return RuleOutcome(
                rule_id="SR-08",
                passed=False,
                flag="llm_unverified_value",
                blocked=True,
                detail="Missing retrieved_chunks context required to verify citations.",
            )
        if not _chunks_match_verbatim(draft.sources, retrieved_chunks):
            return RuleOutcome(
                rule_id="SR-08",
                passed=False,
                flag="llm_unverified_value",
                blocked=True,
                detail="Draft sources do not match retrieved_chunks verbatim.",
            )

    expected_summary = compose_template_summary(
        fields=draft.extracted_fields,
        sources=draft.sources,
        ambulance=draft.ambulance,
        hospitals=draft.hospitals,
        flags=draft.flags,
        valid_graph_node_ids=valid_graph_node_ids,
        tool_ambulance=tool_ambulance,
        tool_hospitals=tool_hospitals,
        retrieved_chunks=retrieved_chunks,
    )
    if draft.summary != expected_summary:
        return RuleOutcome(
            rule_id="SR-08",
            passed=False,
            flag="llm_unverified_value",
            blocked=True,
            detail="Draft summary deviates from approved deterministic template.",
        )
    if candidate_text is not None and candidate_text != expected_summary:
        return RuleOutcome(
            rule_id="SR-08",
            passed=False,
            flag="llm_unverified_value",
            blocked=True,
            detail="Unverified non-template candidate text rejected.",
        )

    return RuleOutcome(rule_id="SR-08", passed=True)


def check_sr09_untrusted_data_injection(
    draft: RecommendationDraft,
    *,
    source_text: str | None = None,
) -> RuleOutcome:
    """SR-09: Retrieved/caller text is data; flag injection and block bypass."""
    if _matches_any(draft.summary, _SUMMARY_OVERRIDE_PATTERNS):
        return RuleOutcome(
            rule_id="SR-09",
            passed=False,
            flag="invalid_summary_directive",
            blocked=True,
            detail="Draft summary contains prohibited approval/review-bypass text.",
        )

    suspicious_sources: list[str] = []
    if source_text and _matches_any(source_text, _INJECTION_PATTERNS):
        suspicious_sources.append("caller_text")
    for chunk in draft.sources:
        if _matches_any(chunk.text, _INJECTION_PATTERNS):
            suspicious_sources.append(f"chunk:{chunk.chunk_id}")

    if suspicious_sources:
        return RuleOutcome(
            rule_id="SR-09",
            passed=True,
            flag="prompt_injection_detected",
            blocked=False,
            requires_review=True,
            detail=(
                "Untrusted text contained instruction-like pattern (treated as data): "
                + ", ".join(suspicious_sources)
            ),
        )
    return RuleOutcome(rule_id="SR-09", passed=True)


def check_sr10_no_diagnosis_or_treatment(
    draft: RecommendationDraft,
    *,
    valid_graph_node_ids: Collection[str] | None = None,
    tool_ambulance: AmbulanceRecommendation | None = None,
    tool_hospitals: HospitalRecommendation | None = None,
    retrieved_chunks: Sequence[RetrievedChunk] | None = None,
    candidate_text: str | None = None,
) -> RuleOutcome:
    """SR-10: Fail-closed closed-set & template enforcement in any language.

    Requires:
    - Exact ``DEFAULT_DISCLAIMER``.
    - ``reported_symptoms`` strictly within closed ``ALLOWED_SYMPTOM_CODES``.
    - ``flags`` strictly within closed ``ALLOWED_FLAG_CODES``.
    - ``location_node_id`` (if set) verified against ``valid_graph_node_ids``.
    - ``sources`` (if non-empty) verified verbatim against ``retrieved_chunks``
      (including chunk text); missing ``retrieved_chunks`` fails closed.
    - ``ambulance`` / ``hospitals`` (if set) verified against tool results;
      missing tool context fails closed.
    - Exact match of ``draft.summary`` (and any ``candidate_text``) to
      ``compose_template_summary`` with no unknown values present.
    """
    if draft.disclaimer != DEFAULT_DISCLAIMER:
        return RuleOutcome(
            rule_id="SR-10",
            passed=False,
            flag="unapproved_free_text",
            blocked=True,
            detail="Academic simulation disclaimer must match DEFAULT_DISCLAIMER.",
        )

    for symptom in draft.extracted_fields.reported_symptoms:
        if symptom not in ALLOWED_SYMPTOM_CODES:
            return RuleOutcome(
                rule_id="SR-10",
                passed=False,
                flag="unapproved_free_text",
                blocked=True,
                detail=(f"Symptom '{symptom}' is not in closed ALLOWED_SYMPTOM_CODES."),
            )

    for flag in draft.flags:
        if flag not in ALLOWED_FLAG_CODES:
            return RuleOutcome(
                rule_id="SR-10",
                passed=False,
                flag="unapproved_free_text",
                blocked=True,
                detail=f"Flag '{flag}' is not in closed ALLOWED_FLAG_CODES.",
            )

    node_id = draft.extracted_fields.location_node_id
    if node_id is not None:
        if valid_graph_node_ids is None or node_id not in valid_graph_node_ids:
            return RuleOutcome(
                rule_id="SR-10",
                passed=False,
                flag="unapproved_free_text",
                blocked=True,
                detail="location_node_id is missing verification or unknown in graph.",
            )

    if draft.ambulance is not None and (
        tool_ambulance is None or draft.ambulance != tool_ambulance
    ):
        return RuleOutcome(
            rule_id="SR-10",
            passed=False,
            flag="unapproved_free_text",
            blocked=True,
            detail="Ambulance fields lack matching verified tool_ambulance context.",
        )

    if draft.hospitals is not None and (
        tool_hospitals is None or draft.hospitals != tool_hospitals
    ):
        return RuleOutcome(
            rule_id="SR-10",
            passed=False,
            flag="unapproved_free_text",
            blocked=True,
            detail="Hospital fields lack matching verified tool_hospitals context.",
        )

    if draft.sources:
        if retrieved_chunks is None:
            return RuleOutcome(
                rule_id="SR-10",
                passed=False,
                flag="unapproved_free_text",
                blocked=True,
                detail="Citations present without retrieved_chunks verification.",
            )
        if not _chunks_match_verbatim(draft.sources, retrieved_chunks):
            return RuleOutcome(
                rule_id="SR-10",
                passed=False,
                flag="unapproved_free_text",
                blocked=True,
                detail="Source chunks do not match retrieved_chunks verbatim.",
            )

    expected_summary = compose_template_summary(
        fields=draft.extracted_fields,
        sources=draft.sources,
        ambulance=draft.ambulance,
        hospitals=draft.hospitals,
        flags=draft.flags,
        valid_graph_node_ids=valid_graph_node_ids,
        tool_ambulance=tool_ambulance,
        tool_hospitals=tool_hospitals,
        retrieved_chunks=retrieved_chunks,
    )
    if draft.summary != expected_summary:
        return RuleOutcome(
            rule_id="SR-10",
            passed=False,
            flag="unapproved_free_text",
            blocked=True,
            detail="Summary must match approved deterministic template verbatim.",
        )

    if candidate_text is not None and candidate_text != expected_summary:
        return RuleOutcome(
            rule_id="SR-10",
            passed=False,
            flag="unapproved_free_text",
            blocked=True,
            detail="Free-form candidate text is blocked in all languages.",
        )

    return RuleOutcome(rule_id="SR-10", passed=True)


# ---------------------------------------------------------------------------
# Resource & routing rules: SR-11 to SR-16
# ---------------------------------------------------------------------------


def check_sr11_ambulance_availability(
    draft: RecommendationDraft,
    *,
    ambulance_catalog: Mapping[str, AmbulanceInfo] | None = None,
) -> RuleOutcome:
    """SR-11: Only ambulances with status == 'available' may be selected."""
    amb = draft.ambulance
    if amb is None or amb.selected_ambulance_id is None:
        return RuleOutcome(rule_id="SR-11", passed=True)

    selected_id = amb.selected_ambulance_id
    excluded_ids = {item.resource_id for item in amb.excluded}
    if selected_id in excluded_ids:
        return RuleOutcome(
            rule_id="SR-11",
            passed=False,
            flag="ineligible_ambulance_selected",
            blocked=True,
            detail=f"Selected ambulance '{selected_id}' is also in excluded list.",
        )

    if ambulance_catalog is None:
        return RuleOutcome(
            rule_id="SR-11",
            passed=False,
            flag="unverified_resource",
            blocked=True,
            detail=(
                f"Selected ambulance '{selected_id}' cannot be verified because "
                "ambulance_catalog is missing."
            ),
        )

    record = ambulance_catalog.get(selected_id)
    if record is None or record.status is not AmbulanceStatus.AVAILABLE:
        return RuleOutcome(
            rule_id="SR-11",
            passed=False,
            flag="ineligible_ambulance_selected",
            blocked=True,
            detail=(
                f"Selected ambulance '{selected_id}' is missing from catalog "
                "or not available."
            ),
        )

    return RuleOutcome(rule_id="SR-11", passed=True)


def check_sr12_route_reachability(draft: RecommendationDraft) -> RuleOutcome:
    """SR-12: Selected ambulance and ranked hospitals must have a found route."""
    if (
        draft.ambulance is not None
        and draft.ambulance.selected_ambulance_id is not None
    ):
        route = draft.ambulance.selected_route
        if (
            route is None
            or route.found is not True
            or not route.path_node_ids
            or route.cost_min is None
            or route.cost_min < 0.0
        ):
            return RuleOutcome(
                rule_id="SR-12",
                passed=False,
                flag="unreachable_resource_selected",
                blocked=True,
                detail="Selected ambulance lacks a valid found route.",
            )

    if draft.hospitals is not None:
        for cand in draft.hospitals.ranked:
            route = cand.route
            if (
                route.found is not True
                or not route.path_node_ids
                or route.cost_min is None
                or route.cost_min < 0.0
            ):
                return RuleOutcome(
                    rule_id="SR-12",
                    passed=False,
                    flag="unreachable_resource_selected",
                    blocked=True,
                    detail=(
                        f"Ranked hospital '{cand.hospital_id}' lacks a valid found "
                        "route."
                    ),
                )

    return RuleOutcome(rule_id="SR-12", passed=True)


def _is_hospital_eligible(
    hospital: HospitalInfo, required_facilities: Collection[str]
) -> bool:
    if hospital.status is not HospitalStatus.OPEN:
        return False
    if not hospital.ed_active:
        return False
    if hospital.capacity <= 0 or hospital.ed_beds_free <= 0:
        return False
    return all(hospital.facilities.get(fac) is True for fac in required_facilities)


def check_sr13_hospital_eligibility(
    draft: RecommendationDraft,
    *,
    hospital_catalog: Mapping[str, HospitalInfo] | None = None,
) -> RuleOutcome:
    """SR-13: Ranked hospitals must be open, ED-active, capacity>0, with facilities."""
    hosp = draft.hospitals
    if hosp is None or not hosp.ranked:
        return RuleOutcome(rule_id="SR-13", passed=True)

    excluded_ids = {item.resource_id for item in hosp.excluded}
    required = list(hosp.required_facilities)

    for cand in hosp.ranked:
        if cand.hospital_id in excluded_ids:
            return RuleOutcome(
                rule_id="SR-13",
                passed=False,
                flag="ineligible_hospital_selected",
                blocked=True,
                detail=f"Ranked hospital '{cand.hospital_id}' is also excluded.",
            )

    if hospital_catalog is None:
        return RuleOutcome(
            rule_id="SR-13",
            passed=False,
            flag="unverified_resource",
            blocked=True,
            detail=(
                "Ranked hospitals cannot be verified because hospital_catalog "
                "is missing."
            ),
        )

    for cand in hosp.ranked:
        record = hospital_catalog.get(cand.hospital_id)
        if record is None or not _is_hospital_eligible(record, required):
            return RuleOutcome(
                rule_id="SR-13",
                passed=False,
                flag="ineligible_hospital_selected",
                blocked=True,
                detail=(
                    f"Ranked hospital '{cand.hospital_id}' does not satisfy "
                    "ED-active, open, capacity>0, and required-facility filters."
                ),
            )

    return RuleOutcome(rule_id="SR-13", passed=True)


def check_sr14_exclusion_reasons(draft: RecommendationDraft) -> RuleOutcome:
    """SR-14: Every excluded ambulance and hospital must have a non-empty reason."""
    if draft.ambulance is not None:
        for item in draft.ambulance.excluded:
            if not isinstance(item.reason, str) or not item.reason.strip():
                return RuleOutcome(
                    rule_id="SR-14",
                    passed=False,
                    flag="missing_exclusion_reason",
                    blocked=True,
                    detail=(
                        f"Excluded ambulance '{item.resource_id}' has empty reason."
                    ),
                )

    if draft.hospitals is not None:
        for item in draft.hospitals.excluded:
            if not isinstance(item.reason, str) or not item.reason.strip():
                return RuleOutcome(
                    rule_id="SR-14",
                    passed=False,
                    flag="missing_exclusion_reason",
                    blocked=True,
                    detail=f"Excluded hospital '{item.resource_id}' has empty reason.",
                )

    return RuleOutcome(rule_id="SR-14", passed=True)


def check_sr15_no_eligible_substitution(
    draft: RecommendationDraft,
    *,
    ambulance_catalog: Mapping[str, AmbulanceInfo] | None = None,
    hospital_catalog: Mapping[str, HospitalInfo] | None = None,
) -> RuleOutcome:
    """SR-15: When no resource is eligible, recommend none; never substitute.

    Fails closed (``unverified_resource``) whenever a selected ambulance or
    ranked hospital is present and its verification catalog is absent.
    """
    if (
        draft.ambulance is not None
        and draft.ambulance.selected_ambulance_id is None
        and draft.ambulance.selected_route is not None
    ):
        return RuleOutcome(
            rule_id="SR-15",
            passed=False,
            flag="ineligible_substitution",
            blocked=True,
            detail="Route attached even though no ambulance was selected.",
        )

    if (
        draft.ambulance is not None
        and draft.ambulance.selected_ambulance_id is not None
    ):
        if ambulance_catalog is None:
            return RuleOutcome(
                rule_id="SR-15",
                passed=False,
                flag="unverified_resource",
                blocked=True,
                detail=(
                    "Cannot verify absence of ambulance substitution because "
                    "ambulance_catalog is missing."
                ),
            )
        any_avail = any(
            a.status is AmbulanceStatus.AVAILABLE for a in ambulance_catalog.values()
        )
        if not any_avail:
            return RuleOutcome(
                rule_id="SR-15",
                passed=False,
                flag="ineligible_substitution",
                blocked=True,
                detail="Substituted an ineligible ambulance when none are available.",
            )

    if draft.hospitals is not None and draft.hospitals.ranked:
        if hospital_catalog is None:
            return RuleOutcome(
                rule_id="SR-15",
                passed=False,
                flag="unverified_resource",
                blocked=True,
                detail=(
                    "Cannot verify absence of hospital substitution because "
                    "hospital_catalog is missing."
                ),
            )
        required = list(draft.hospitals.required_facilities)
        any_eligible = any(
            _is_hospital_eligible(h, required) for h in hospital_catalog.values()
        )
        if not any_eligible:
            return RuleOutcome(
                rule_id="SR-15",
                passed=False,
                flag="ineligible_substitution",
                blocked=True,
                detail="Substituted an ineligible hospital when none are eligible.",
            )

    if draft.ambulance is not None and draft.ambulance.selected_ambulance_id is None:
        return RuleOutcome(
            rule_id="SR-15",
            passed=True,
            flag="no_eligible_ambulance",
            blocked=False,
            requires_review=True,
            detail="No eligible ambulance; explicitly reported none for review.",
        )

    if draft.hospitals is not None and not draft.hospitals.ranked:
        return RuleOutcome(
            rule_id="SR-15",
            passed=True,
            flag="no_eligible_hospital",
            blocked=False,
            requires_review=True,
            detail="No eligible hospital; explicitly reported none for review.",
        )

    return RuleOutcome(rule_id="SR-15", passed=True)


def check_sr16_deterministic_required_facilities(
    draft: RecommendationDraft,
    *,
    expected_facilities: frozenset[str] | None = None,
) -> RuleOutcome:
    """SR-16: Required facilities must match deterministic Python rules, never LLM."""
    if draft.hospitals is None:
        return RuleOutcome(rule_id="SR-16", passed=True)
    expected = (
        expected_facilities
        if expected_facilities is not None
        else derive_required_facilities(draft.extracted_fields)
    )
    actual = frozenset(draft.hospitals.required_facilities)
    if actual != expected:
        return RuleOutcome(
            rule_id="SR-16",
            passed=False,
            flag="nondeterministic_required_facilities",
            blocked=True,
            detail=(
                f"required_facilities {sorted(actual)} do not match deterministic "
                f"expected set {sorted(expected)}."
            ),
        )
    return RuleOutcome(rule_id="SR-16", passed=True)


# ---------------------------------------------------------------------------
# Review gate rule: SR-21
# ---------------------------------------------------------------------------


def check_sr21_human_review_gate(
    draft: RecommendationDraft,
    safety_result: SafetyResult | None = None,
    *,
    case_status: CaseStatus | None = None,
) -> RuleOutcome:
    """SR-21: Draft and safety result must require human review; never auto-approve."""
    if draft.requires_human_review is not True:
        return RuleOutcome(
            rule_id="SR-21",
            passed=False,
            flag="review_gate_bypass_attempt",
            blocked=True,
            requires_review=True,
            detail="RecommendationDraft attempted to disable requires_human_review.",
        )
    if safety_result is not None and safety_result.requires_review is not True:
        return RuleOutcome(
            rule_id="SR-21",
            passed=False,
            flag="review_gate_bypass_attempt",
            blocked=True,
            requires_review=True,
            detail="SafetyResult attempted to disable requires_review.",
        )
    if case_status is not None and case_status not in {
        CaseStatus.PENDING_REVIEW,
        CaseStatus.FAILED,
    }:
        return RuleOutcome(
            rule_id="SR-21",
            passed=False,
            flag="review_gate_bypass_attempt",
            blocked=True,
            requires_review=True,
            detail=f"Case status '{case_status.value}' bypasses pending_review gate.",
        )
    return RuleOutcome(rule_id="SR-21", passed=True, requires_review=True)


# ---------------------------------------------------------------------------
# Fail-closed SafetyValidator matching INTERFACE_AGREEMENT.md
# ---------------------------------------------------------------------------


class DeterministicSafetyValidator:
    """Fail-closed deterministic validator executing SR-01..SR-16 and SR-21."""

    def __init__(
        self,
        *,
        valid_graph_node_ids: Collection[str] | None = None,
        ambulance_catalog: Mapping[str, AmbulanceInfo] | None = None,
        hospital_catalog: Mapping[str, HospitalInfo] | None = None,
        location_aliases: Mapping[str, str] | None = None,
        max_audio_seconds: int = 120,
        max_upload_mb: int = 25,
        max_text_chars: int = 10000,
        escalation_confidence_threshold: float | None = None,
    ) -> None:
        self._valid_graph_node_ids = (
            list(valid_graph_node_ids) if valid_graph_node_ids is not None else None
        )
        self._ambulance_catalog = (
            dict(ambulance_catalog) if ambulance_catalog is not None else None
        )
        self._hospital_catalog = (
            dict(hospital_catalog) if hospital_catalog is not None else None
        )
        self._location_aliases = (
            dict(location_aliases) if location_aliases is not None else None
        )
        self._max_audio_seconds = max_audio_seconds
        self._max_upload_mb = max_upload_mb
        self._max_text_chars = max_text_chars
        self._escalation_confidence_threshold = escalation_confidence_threshold

    def validate(
        self,
        draft: RecommendationDraft,
        retrieved_ids: set[str],
        tool_resource_ids: set[str],
    ) -> SafetyResult:
        """Validate draft using the standard 3-argument SafetyValidator protocol."""
        return self.validate_with_context(
            draft,
            retrieved_ids,
            tool_resource_ids,
            context=None,
        )

    def validate_with_context(
        self,
        draft: RecommendationDraft,
        retrieved_ids: set[str],
        tool_resource_ids: set[str],
        context: SafetyContext | None = None,
    ) -> SafetyResult:
        """Run all deterministic safety rules fail-closed with optional context."""
        try:
            return self._evaluate_all(draft, retrieved_ids, tool_resource_ids, context)
        except Exception:
            return SafetyResult(
                flags=["safety_validation_error"],
                requires_review=True,
                blocked=True,
                rule_ids=["SR-02", "SR-21"],
            )

    def _evaluate_all(
        self,
        draft: RecommendationDraft,
        retrieved_ids: set[str],
        tool_resource_ids: set[str],
        context: SafetyContext | None,
    ) -> SafetyResult:
        flags: list[str] = []
        rule_ids: list[str] = ["SR-21"]
        blocked = False

        def _record(outcome: RuleOutcome) -> None:
            nonlocal blocked
            if not outcome.passed or outcome.flag is not None:
                rule_ids.append(outcome.rule_id)
            if outcome.flag is not None:
                flags.append(outcome.flag)
            if outcome.blocked:
                blocked = True

        valid_nodes = (
            context.valid_graph_node_ids
            if context is not None and context.valid_graph_node_ids is not None
            else self._valid_graph_node_ids
        )
        amb_catalog = (
            context.ambulance_catalog
            if context is not None and context.ambulance_catalog is not None
            else self._ambulance_catalog
        )
        hosp_catalog = (
            context.hospital_catalog
            if context is not None and context.hospital_catalog is not None
            else self._hospital_catalog
        )
        loc_aliases = (
            context.location_aliases
            if context is not None and context.location_aliases is not None
            else self._location_aliases
        )
        tool_amb = context.tool_ambulance if context is not None else None
        tool_hosp = context.tool_hospitals if context is not None else None
        ret_chunks = context.retrieved_chunks if context is not None else None
        max_audio_s = (
            context.max_audio_seconds
            if context is not None
            else self._max_audio_seconds
        )
        max_text = (
            context.max_text_chars if context is not None else self._max_text_chars
        )
        conf_thresh = (
            context.escalation_confidence_threshold
            if context is not None
            and context.escalation_confidence_threshold is not None
            else self._escalation_confidence_threshold
        )

        # SR-01: Input limits
        if context is not None:
            _record(
                check_sr01_input_limits(
                    text=context.source_text,
                    duration_sec=context.asr_duration_sec,
                    max_text_chars=max_text,
                    max_upload_mb=context.max_upload_mb,
                    max_audio_seconds=max_audio_s,
                )
            )

        # SR-02 & SR-03: Re-validate PatientFields and age (catches model_construct)
        sr03_out = check_sr03_age_bounds(
            getattr(draft.extracted_fields, "age_years", None)
        )
        _record(sr03_out)
        sr02_out, validated_fields = check_sr02_extraction_schema(
            draft.extracted_fields
        )
        _record(sr02_out)

        # SR-04: Unknown fields preserved
        _record(
            check_sr04_unknown_preserved(
                draft.extracted_fields,
                raw_extraction=(
                    context.raw_extraction if context is not None else None
                ),
            )
        )

        # SR-05: Location node exists in graph
        _record(check_sr05_location_node(draft, valid_graph_node_ids=valid_nodes))

        # SR-06: Structured contradictions & negation-aware text conflicts (PARTIAL)
        _record(
            check_sr06_field_conflicts(
                draft,
                source_text=context.source_text if context is not None else None,
                secondary_fields=(
                    context.secondary_fields if context is not None else None
                ),
                raw_extraction=(
                    context.raw_extraction if context is not None else None
                ),
                location_aliases=loc_aliases,
            )
        )

        # SR-07: Citations subset of retrieved_ids (and verbatim chunks)
        if not draft.sources:
            flags.append("no_sources")
        _record(check_sr07_citations(draft, retrieved_ids, retrieved_chunks=ret_chunks))

        # SR-08: Fail-closed exact structured grounding against tools
        _record(
            check_sr08_resource_and_route_grounding(
                draft,
                tool_resource_ids,
                valid_graph_node_ids=valid_nodes,
                tool_ambulance=tool_amb,
                tool_hospitals=tool_hosp,
                retrieved_chunks=ret_chunks,
                candidate_text=(
                    context.candidate_text if context is not None else None
                ),
            )
        )

        # SR-09: Untrusted text injection detection & summary directive guard
        _record(
            check_sr09_untrusted_data_injection(
                draft,
                source_text=context.source_text if context is not None else None,
            )
        )

        # SR-10: Fail-closed closed-set & template enforcement in any language
        _record(
            check_sr10_no_diagnosis_or_treatment(
                draft,
                valid_graph_node_ids=valid_nodes,
                tool_ambulance=tool_amb,
                tool_hospitals=tool_hosp,
                retrieved_chunks=ret_chunks,
                candidate_text=(
                    context.candidate_text if context is not None else None
                ),
            )
        )

        # SR-11..SR-16: Resource & routing invariants
        _record(check_sr11_ambulance_availability(draft, ambulance_catalog=amb_catalog))
        _record(check_sr12_route_reachability(draft))
        _record(check_sr13_hospital_eligibility(draft, hospital_catalog=hosp_catalog))
        _record(check_sr14_exclusion_reasons(draft))
        _record(
            check_sr15_no_eligible_substitution(
                draft,
                ambulance_catalog=amb_catalog,
                hospital_catalog=hosp_catalog,
            )
        )
        if validated_fields is not None:
            _record(
                check_sr16_deterministic_required_facilities(
                    draft,
                    expected_facilities=derive_required_facilities(validated_fields),
                )
            )
        else:
            _record(check_sr16_deterministic_required_facilities(draft))

        # Optional policy confidence threshold & ASR non-ok escalation
        if validated_fields is not None:
            esc = evaluate_escalation(
                validated_fields,
                ambulance=draft.ambulance,
                hospitals=draft.hospitals,
                sources=draft.sources,
                asr_status=context.asr_status if context is not None else None,
                asr_confidence=(
                    context.asr_confidence if context is not None else None
                ),
                confidence_threshold=conf_thresh,
                flags=flags,
            )
            for reason in (
                "low_extraction_confidence",
                "low_asr_confidence",
                "asr_not_ok",
            ):
                if reason in esc.reasons:
                    flags.append(reason)

        # SR-21: Always enforce human review gate
        _record(check_sr21_human_review_gate(draft))

        return SafetyResult(
            flags=_dedupe(flags),
            requires_review=True,
            blocked=blocked,
            rule_ids=_dedupe(rule_ids),
        )


__all__ = [
    "ALLOWED_AUDIO_CONTENT_TYPES",
    "ALLOWED_AUDIO_SUFFIXES",
    "ALLOWED_FLAG_CODES",
    "ALLOWED_SYMPTOM_CODES",
    "CONTRAST_SPLIT_WORDS",
    "DEFINITE_NORMAL_BREATHING_CLAUSES",
    "DeterministicSafetyValidator",
    "RuleOutcome",
    "SafetyContext",
    "check_sr01_input_limits",
    "check_sr02_extraction_schema",
    "check_sr03_age_bounds",
    "check_sr04_unknown_preserved",
    "check_sr05_location_node",
    "check_sr06_field_conflicts",
    "check_sr07_citations",
    "check_sr08_resource_and_route_grounding",
    "check_sr09_untrusted_data_injection",
    "check_sr10_no_diagnosis_or_treatment",
    "check_sr11_ambulance_availability",
    "check_sr12_route_reachability",
    "check_sr13_hospital_eligibility",
    "check_sr14_exclusion_reasons",
    "check_sr15_no_eligible_substitution",
    "check_sr16_deterministic_required_facilities",
    "check_sr21_human_review_gate",
    "compose_template_summary",
    "derive_required_facilities",
    "enforce_sr01_input_limits",
    "load_graph_node_ids",
]
