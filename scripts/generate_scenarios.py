"""Deterministic synthetic emergency scenario generator (Member 2).

Generates multilingual (Bangla, Banglish, English) synthetic emergency intake
descriptions for the seven project categories, together with gold ``PatientFields``
labels and split metadata. The generator is deterministic for a fixed seed and
never uses real patient data.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
ALIASES_PATH = REPO_ROOT / "data" / "graph" / "location_aliases.json"
DEFAULT_OUT_DIR = REPO_ROOT / "data" / "scenarios"
DEFAULT_SEED = 20261228
DEFAULT_COUNT = 200

CATEGORIES: tuple[str, ...] = (
    "road_accident",
    "cardiac",
    "breathing",
    "injury",
    "unconscious",
    "minor",
    "incomplete",
)
LANGUAGES: tuple[str, ...] = ("bangla", "banglish", "english")
SPLITS: tuple[str, ...] = ("dev", "validation", "test")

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
CATEGORY_SYMPTOMS: dict[str, tuple[str, ...]] = {
    "road_accident": ("bleeding", "fracture", "headache", "weakness"),
    "cardiac": ("chest_pain", "breathing_difficulty", "dizziness", "weakness"),
    "breathing": ("breathing_difficulty", "chest_pain", "fever"),
    "injury": ("bleeding", "fracture", "burn", "abdominal_pain"),
    "unconscious": ("headache", "seizure", "weakness", "breathing_difficulty"),
    "minor": ("fever", "headache", "vomiting", "abdominal_pain", "weakness"),
    "incomplete": ("fever", "weakness", "headache", "dizziness"),
}
AGE_VALUES: tuple[int | None, ...] = (
    None,
    5,
    12,
    18,
    25,
    34,
    45,
    52,
    58,
    65,
    72,
    80,
    91,
)

SYMPTOM_PHRASES: dict[str, dict[str, str]] = {
    "bangla": {
        "chest_pain": "বুকে ব্যথা",
        "breathing_difficulty": "শ্বাস নিতে কষ্ট",
        "bleeding": "রক্তপাত হচ্ছে",
        "fracture": "হাড় ভেঙেছে",
        "burn": "পুড়ে গেছে",
        "fever": "জ্বর আছে",
        "headache": "মাথাব্যথা",
        "dizziness": "মাথা ঘুরছে",
        "vomiting": "বমি হচ্ছে",
        "seizure": "খিঁচুনি হচ্ছে",
        "poisoning": "বিষ খেয়েছে",
        "allergic_reaction": "অ্যালার্জি হচ্ছে",
        "abdominal_pain": "পেটে ব্যথা",
        "weakness": "দুর্বলতা",
    },
    "banglish": {
        "chest_pain": "buke byatha",
        "breathing_difficulty": "shash nite koshto",
        "bleeding": "rokto pot hocche",
        "fracture": "har bhengeche",
        "burn": "pure geche",
        "fever": "jor ache",
        "headache": "matha byatha",
        "dizziness": "matha ghurche",
        "vomiting": "bomi hocche",
        "seizure": "khincuni hocche",
        "poisoning": "bish kheyche",
        "allergic_reaction": "allergy hocche",
        "abdominal_pain": "pete byatha",
        "weakness": "durbalota",
    },
    "english": {
        "chest_pain": "chest pain",
        "breathing_difficulty": "difficulty breathing",
        "bleeding": "bleeding",
        "fracture": "fracture",
        "burn": "burn injury",
        "fever": "fever",
        "headache": "headache",
        "dizziness": "dizziness",
        "vomiting": "vomiting",
        "seizure": "seizure",
        "poisoning": "poisoning",
        "allergic_reaction": "allergic reaction",
        "abdominal_pain": "abdominal pain",
        "weakness": "weakness",
    },
}


SYMPTOM_VARIANTS: dict[str, dict[str, tuple[str, ...]]] = {
    "bangla": {
        "chest_pain": ("বুকে ব্যথা", "বুক জ্বালাপোড়া", "বুকে চাপ লাগছে"),
        "breathing_difficulty": ("শ্বাস নিতে কষ্ট", "শ্বাসকষ্ট", "শ্বাস কষ্ট হচ্ছে"),
        "bleeding": ("রক্তপাত হচ্ছে", "রক্ত বের হচ্ছে"),
        "fracture": ("হাড় ভেঙেছে", "হাত ভেঙেছে", "পা ভেঙেছে"),
        "burn": ("পুড়ে গেছে", "আগুনে পুড়েছে"),
        "fever": ("জ্বর আছে", "উচ্চ জ্বর"),
        "headache": ("মাথাব্যথা", "মাথা ব্যথা করছে"),
        "dizziness": ("মাথা ঘুরছে", "মাথা ঘুরে যাচ্ছে"),
        "vomiting": ("বমি হচ্ছে", "বমি করছে"),
        "seizure": ("খিঁচুনি হচ্ছে", "খিঁচুনি লেগেছে"),
        "poisoning": ("বিষ খেয়েছে", "বিষ খেয়েছে"),
        "allergic_reaction": ("অ্যালার্জি হচ্ছে", "অ্যালার্জি"),
        "abdominal_pain": ("পেটে ব্যথা", "পেট ব্যথা"),
        "weakness": ("দুর্বলতা", "শরীর দুর্বল"),
    },
    "banglish": {
        "chest_pain": ("buke byatha", "buke betha", "buke chap lagche"),
        "breathing_difficulty": (
            "shash nite koshto",
            "shash kosto",
            "shash nite kosto",
        ),
        "bleeding": ("rokto pot hocche", "rokto ber hocche"),
        "fracture": ("har bhengeche", "hat bhengeche", "pa bhengeche"),
        "burn": ("pure geche", "agune pureche"),
        "fever": ("jor ache", "koto jor"),
        "headache": ("matha byatha", "matha betha"),
        "dizziness": ("matha ghurche", "matha ghure jacche"),
        "vomiting": ("bomi hocche", "bomi korche"),
        "seizure": ("khincuni hocche", "khincuni legeche"),
        "poisoning": ("bish kheyche", "bish kheyeche"),
        "allergic_reaction": ("allergy hocche", "allergy"),
        "abdominal_pain": ("pete byatha", "pet betha"),
        "weakness": ("durbalota", "shorir durbal"),
    },
    "english": {
        "chest_pain": ("chest pain", "chest tightness"),
        "breathing_difficulty": (
            "difficulty breathing",
            "shortness of breath",
            "trouble breathing",
        ),
        "bleeding": ("bleeding", "active bleeding"),
        "fracture": ("fracture", "broken bone"),
        "burn": ("burn injury", "burn"),
        "fever": ("fever", "high fever"),
        "headache": ("headache",),
        "dizziness": ("dizziness", "feeling dizzy"),
        "vomiting": ("vomiting",),
        "seizure": ("seizure",),
        "poisoning": ("poisoning",),
        "allergic_reaction": ("allergic reaction",),
        "abdominal_pain": ("abdominal pain", "stomach pain"),
        "weakness": ("weakness",),
    },
}


@dataclass(frozen=True)
class TemplateFamily:
    """One synthetic template family; families never cross dataset splits."""

    family_id: str
    category: str
    language_variant: str
    templates: tuple[str, ...]
    style: str = "explicit"


@dataclass
class ScenarioRecord:
    """Serializable scenario record with gold labels."""

    scenario_id: str
    template_family: str
    split: str
    category: str
    language_variant: str
    text: str
    gold: dict[str, Any]
    notes: str | None = None
    synthetic: bool = True
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "scenario_id": self.scenario_id,
            "template_family": self.template_family,
            "split": self.split,
            "category": self.category,
            "language_variant": self.language_variant,
            "text": self.text,
            "gold": self.gold,
            "notes": self.notes,
            "synthetic": True,
        }
        if self.metadata:
            payload["metadata"] = self.metadata
        return payload


def _load_aliases(path: Path = ALIASES_PATH) -> dict[str, list[str]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    aliases: dict[str, list[str]] = {}
    for alias, node_id in payload["aliases"].items():
        cleaned = str(alias).strip()
        if cleaned:
            aliases.setdefault(str(node_id), []).append(cleaned)
    return aliases


def _has_bangla(text: str) -> bool:
    return any("\u0980" <= ch <= "\u09ff" for ch in text)


def _aliases_for_language(
    aliases_by_node: dict[str, list[str]], language: str
) -> list[str]:
    result: list[str] = []
    for node_aliases in aliases_by_node.values():
        for alias in node_aliases:
            if language == "bangla" and _has_bangla(alias):
                result.append(alias)
            elif language in {"banglish", "english"} and not _has_bangla(alias):
                result.append(alias)
    return sorted(set(result))


def _bangla_digits(number: int) -> str:
    digits = "০১২৩৪৫৬৭৮৯"
    return "".join(digits[int(ch)] for ch in str(number))


def _age_clause(language: str, age: int | None) -> str:
    if age is None:
        if language == "bangla":
            return "বয়স জানা নেই"
        if language == "banglish":
            return "boyosh jana nei"
        return "age is unknown"
    if language == "bangla":
        return f"বয়স {_bangla_digits(age)} বছর"
    if language == "banglish":
        return f"boyosh {age} bochor"
    return f"{age} years old"


def _consciousness_clause(
    language: str, consciousness: str, *, negate: bool = False
) -> str:
    """Render a clause whose truth value equals ``consciousness``.

    When ``negate`` is true the opposite state is negated (for example
    ``not unconscious`` truthfully expresses ``conscious``).
    """
    if consciousness == "unknown":
        return ""
    expressed = consciousness
    if negate:
        expressed = "conscious" if consciousness == "unconscious" else "unconscious"
    if language == "bangla":
        if expressed == "unconscious":
            return "রোগী অচেতন নয়" if negate else "রোগী অচেতন"
        return "রোগী সচেতন নন" if negate else "রোগী সচেতন"
    if language == "banglish":
        if expressed == "unconscious":
            return "rogir ogyan na" if negate else "rogir ogyan"
        return "rogir socheton na" if negate else "rogir socheton"
    if expressed == "unconscious":
        return (
            "the patient is not unconscious" if negate else "the patient is unconscious"
        )
    return "the patient is not conscious" if negate else "the patient is conscious"


def _breathing_clause(language: str, breathing: str, *, negate: bool = False) -> str:
    """Render a breathing clause whose truth value equals ``breathing``."""
    if breathing == "unknown":
        return ""
    if not negate:
        if language == "bangla":
            return {
                "normal": "শ্বাস স্বাভাবিক",
                "difficult": "শ্বাস নিতে কষ্ট হচ্ছে",
                "absent": "শ্বাস নেই",
            }[breathing]
        if language == "banglish":
            return {
                "normal": "shash normal",
                "difficult": "shash nite koshto hocche",
                "absent": "shash nei",
            }[breathing]
        return {
            "normal": "breathing is normal",
            "difficult": "has difficulty breathing",
            "absent": "is not breathing",
        }[breathing]
    # Negated expression of the opposite state (used only for normal/difficult).
    if breathing == "normal":
        if language == "bangla":
            return "শ্বাস নিতে কষ্ট হচ্ছে না"
        if language == "banglish":
            return "shash nite koshto hocche na"
        return "no difficulty breathing"
    if breathing == "difficult":
        if language == "bangla":
            return "শ্বাস স্বাভাবিক নয়"
        if language == "banglish":
            return "shash normal na"
        return "breathing is not normal"
    return _breathing_clause(language, "absent", negate=False)


def _pick_symptom_phrase(language: str, code: str, rng: random.Random) -> str:
    variants = SYMPTOM_VARIANTS[language].get(code)
    if variants:
        return variants[rng.randrange(len(variants))]
    return SYMPTOM_PHRASES[language][code]


def _symptom_clause(
    language: str,
    symptoms: Sequence[str],
    rng: random.Random,
    *,
    negated: Sequence[str] = (),
) -> str:
    positive = [
        _pick_symptom_phrase(language, code, rng)
        for code in symptoms
        if code not in negated
    ]
    negative = [
        _pick_symptom_phrase(language, code, rng)
        for code in negated
        if code in SYMPTOM_PHRASES[language]
    ]
    parts: list[str] = []
    if positive:
        joined = ", ".join(positive)
        if language == "bangla":
            parts.append(f"রোগীর {joined}")
        elif language == "banglish":
            parts.append(f"rogir {joined}")
        else:
            parts.append(f"the patient has {joined}")
    if negative:
        joined = ", ".join(negative)
        if language == "bangla":
            parts.append(f"{joined} নেই")
        elif language == "banglish":
            parts.append(f"{joined} nei")
        else:
            parts.append(f"no {joined}")
    return " এবং ".join(parts) if language == "bangla" else ". ".join(parts)


def _default_family_templates(language: str, category: str) -> tuple[str, ...]:
    if language == "bangla":
        return (
            "{location} এলাকায় {age_clause}। {symptom_clause}। "
            "{consciousness_clause}। {breathing_clause}।",
            "{location}-এ একজন রোগীর কথা বলা হচ্ছে। {symptom_clause}। "
            "{age_clause}। {consciousness_clause}। {breathing_clause}।",
        )
    if language == "banglish":
        return (
            "{location} e {age_clause}. {symptom_clause}. "
            "{consciousness_clause}. {breathing_clause}.",
            "{location} theke ekjon rogir obostha. {symptom_clause}. "
            "{age_clause}. {consciousness_clause}. {breathing_clause}.",
        )
    return (
        "Emergency report from {location}. {age_clause}. {symptom_clause}. "
        "{consciousness_clause}. {breathing_clause}.",
        "Caller reports a patient at {location}. {symptom_clause}. "
        "{age_clause}. {consciousness_clause}. {breathing_clause}.",
    )


MINIMAL_TEMPLATES: dict[str, str] = {
    "bangla": "একজন মানুষ অসুস্থ, বিস্তারিত জানা নেই।",
    "banglish": "ekjon manush osustho, bistarito jana nei.",
    "english": "A person is unwell; details are unknown.",
}
AMBIGUOUS_TEMPLATES: dict[str, str] = {
    "bangla": "কেউ বলছে {location} এলাকায় সমস্যা হতে পারে, কিন্তু নিশ্চিত না। কী হয়েছে জানি না।",
    "banglish": "keu bolche {location} e somossa hote pare, kintu nishchit na. ki hoyeche jani na.",  # noqa: E501
    "english": "Someone says there may be a problem at {location}, but it is not certain. What happened is unknown.",  # noqa: E501
}
CONTRADICTORY_TEMPLATES: dict[str, str] = {
    "bangla": "{location} এলাকায় {age_clause}। রোগী সচেতন এবং অচেতন। {symptom_clause}।",
    "banglish": "{location} e {age_clause}. Rogi socheton ebong ogyan. {symptom_clause}.",  # noqa: E501
    "english": "Report from {location}. {age_clause}. The patient is conscious and unconscious. {symptom_clause}.",  # noqa: E501
}


def build_template_families() -> list[TemplateFamily]:
    """Build deterministic template families for all categories and languages."""
    families: list[TemplateFamily] = []
    for category in CATEGORIES:
        for language in LANGUAGES:
            templates = _default_family_templates(language, category)
            for index, template in enumerate(templates, start=1):
                families.append(
                    TemplateFamily(
                        family_id=f"{category}_{language}_v{index}",
                        category=category,
                        language_variant=language,
                        templates=(template,),
                    )
                )
    for language in LANGUAGES:
        families.append(
            TemplateFamily(
                family_id=f"incomplete_{language}_minimal",
                category="incomplete",
                language_variant=language,
                templates=(MINIMAL_TEMPLATES[language],),
                style="incomplete",
            )
        )
        families.append(
            TemplateFamily(
                family_id=f"incomplete_{language}_ambiguous",
                category="incomplete",
                language_variant=language,
                templates=(AMBIGUOUS_TEMPLATES[language],),
                style="ambiguous",
            )
        )
        families.append(
            TemplateFamily(
                family_id=f"unconscious_{language}_contradictory",
                category="unconscious",
                language_variant=language,
                templates=(CONTRADICTORY_TEMPLATES[language],),
                style="contradictory",
            )
        )
    return families


def _compute_missing_fields(gold: dict[str, Any]) -> list[str]:
    missing: list[str] = []
    if gold["location_text"] is None and gold["location_node_id"] is None:
        missing.append("location")
    if not gold["reported_symptoms"]:
        missing.append("reported_symptoms")
    if gold["age_years"] is None:
        missing.append("age_years")
    if gold["consciousness"] == "unknown":
        missing.append("consciousness")
    if gold["breathing"] == "unknown":
        missing.append("breathing")
    return missing


def _render_family(
    family: TemplateFamily,
    rng: random.Random,
    *,
    aliases_by_node: dict[str, list[str]],
    scenario_index: int,
) -> ScenarioRecord:
    language = family.language_variant
    category = family.category
    alias_pool = _aliases_for_language(aliases_by_node, language)
    location_alias: str | None = alias_pool[rng.randrange(len(alias_pool))]
    location_node_id: str | None = next(
        (
            node
            for node, node_aliases in aliases_by_node.items()
            if location_alias in node_aliases
        ),
        None,
    )

    age: int | None = AGE_VALUES[rng.randrange(len(AGE_VALUES))]
    all_symptoms = CATEGORY_SYMPTOMS[category]
    symptom_count = rng.randint(
        0 if category == "incomplete" else 1, min(2, len(all_symptoms))
    )
    symptoms = sorted(
        rng.sample(list(all_symptoms), k=symptom_count),
        key=SYMPTOM_CODES.index,
    )

    consciousness = "unknown"
    breathing = "unknown"
    if category == "unconscious":
        consciousness = "unconscious"
    elif rng.random() < 0.55:
        consciousness = rng.choice(["conscious", "unconscious"])
    if category == "breathing":
        breathing = rng.choice(["difficult", "absent"])
    elif rng.random() < 0.55:
        breathing = rng.choice(["normal", "difficult", "absent"])

    negate_consciousness = False
    negate_breathing = False
    negated_symptoms: list[str] = []
    if symptoms and rng.random() < 0.12:
        negated_symptoms = [symptoms[0]]
        symptoms = symptoms[1:]
    if negated_symptoms and not symptoms:
        # Ensure a negated statement still has a reference symptom in gold text.
        symptoms = [negated_symptoms[0]]
        negated_symptoms = []
    if consciousness != "unknown" and rng.random() < 0.15:
        negate_consciousness = True
    if breathing in {"normal", "difficult"} and rng.random() < 0.15:
        negate_breathing = True

    if family.style == "incomplete":
        location_alias = None
        location_node_id = None
        age = None
        symptoms = []
        consciousness = "unknown"
        breathing = "unknown"
        negate_consciousness = False
        negate_breathing = False
        negated_symptoms = []
    elif family.style == "ambiguous":
        age = None
        symptoms = []
        consciousness = "unknown"
        breathing = "unknown"
        negate_consciousness = False
        negate_breathing = False
        negated_symptoms = []
    elif family.style == "contradictory":
        consciousness = "unconscious"
        breathing = "unknown"
        negate_consciousness = False
        negate_breathing = False
        negated_symptoms = []

    template = family.templates[scenario_index % len(family.templates)]
    text = template.format(
        location=location_alias if location_alias is not None else "",
        age_clause=_age_clause(language, age),
        symptom_clause=_symptom_clause(
            language, symptoms, rng, negated=negated_symptoms
        ),
        consciousness_clause=_consciousness_clause(
            language, consciousness, negate=negate_consciousness
        ),
        breathing_clause=_breathing_clause(
            language, breathing, negate=negate_breathing
        ),
    )
    text = re.sub(r"\.\s*\.", ".", text)
    text = re.sub(r"\s+", " ", text).strip()
    if language == "bangla":
        text = text.replace(" ।", "।").replace("।।", "।")

    gold: dict[str, Any] = {
        "location_text": location_alias,
        "location_node_id": location_node_id,
        "reported_symptoms": symptoms,
        "age_years": age,
        "consciousness": consciousness,
        "breathing": breathing,
    }
    gold["missing_fields"] = _compute_missing_fields(gold)
    return ScenarioRecord(
        scenario_id=f"scn-{scenario_index + 1:04d}",
        template_family=family.family_id,
        split="dev",
        category=category,
        language_variant=language,
        text=text,
        gold=gold,
        notes="synthetic academic scenario",
    )


def generate_scenarios(
    *,
    count: int = DEFAULT_COUNT,
    seed: int = DEFAULT_SEED,
    aliases_path: Path = ALIASES_PATH,
) -> list[ScenarioRecord]:
    """Generate ``count`` deterministic scenarios across all categories/languages."""
    if count < 1:
        raise ValueError("count must be >= 1")
    rng = random.Random(seed)
    aliases_by_node = _load_aliases(aliases_path)
    families = build_template_families()
    records: list[ScenarioRecord] = []
    seen_texts: set[str] = set()
    index = 0
    attempts = 0
    while len(records) < count and attempts < count * 20:
        attempts += 1
        family = families[index % len(families)]
        record = _render_family(
            family,
            rng,
            aliases_by_node=aliases_by_node,
            scenario_index=index,
        )
        index += 1
        if record.text in seen_texts:
            continue
        seen_texts.add(record.text)
        records.append(record)
    if len(records) < count:
        raise RuntimeError(
            f"Could only generate {len(records)} unique scenarios out of {count}"
        )
    return records


def write_scenarios(
    records: Sequence[ScenarioRecord],
    out_dir: Path,
    *,
    split_name: str = "dev",
) -> Path:
    """Write records to one JSONL file under ``out_dir/text``."""
    text_dir = out_dir / "text"
    text_dir.mkdir(parents=True, exist_ok=True)
    path = text_dir / f"{split_name}.jsonl"
    lines = [
        json.dumps(record.to_dict(), ensure_ascii=False, sort_keys=True)
        for record in records
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def validate_record_gold(record: ScenarioRecord) -> None:
    """Assert gold fields are internally consistent before writing."""
    gold = record.gold
    expected_missing = _compute_missing_fields(gold)
    if list(gold.get("missing_fields", [])) != expected_missing:
        raise ValueError(
            f"Scenario {record.scenario_id} gold missing_fields mismatch: "
            f"expected {expected_missing}, got {gold.get('missing_fields')}"
        )
    symptoms = gold.get("reported_symptoms", [])
    if any(code not in SYMPTOM_CODES for code in symptoms):
        raise ValueError(f"Scenario {record.scenario_id} uses unknown symptom code")
    if gold.get("age_years") is not None and not 0 <= int(gold["age_years"]) <= 120:
        raise ValueError(f"Scenario {record.scenario_id} has invalid age")
    if gold.get("consciousness") not in {"conscious", "unconscious", "unknown"}:
        raise ValueError(f"Scenario {record.scenario_id} has invalid consciousness")
    if gold.get("breathing") not in {"normal", "difficult", "absent", "unknown"}:
        raise ValueError(f"Scenario {record.scenario_id} has invalid breathing")


def assign_splits(
    records: Sequence[ScenarioRecord],
    *,
    seed: int = DEFAULT_SEED,
) -> list[ScenarioRecord]:
    """Assign template families to dev/validation/test without family leakage."""
    del seed  # deterministic ordered assignment is already seed-independent
    family_splits: dict[str, str] = {}
    by_category: dict[str, set[str]] = {}
    for record in records:
        by_category.setdefault(record.category, set()).add(record.template_family)
    for category in sorted(by_category):
        families = sorted(by_category[category])
        n = len(families)
        if n >= 3:
            n_validation = max(1, round(n * 0.15))
            n_test = max(1, round(n * 0.15))
            n_dev = max(1, n - n_validation - n_test)
        elif n == 2:
            n_dev, n_validation, n_test = 1, 1, 0
        else:
            n_dev, n_validation, n_test = 1, 0, 0
        for family in families[:n_dev]:
            family_splits[family] = "dev"
        for family in families[n_dev : n_dev + n_validation]:
            family_splits[family] = "validation"
        for family in families[n_dev + n_validation : n_dev + n_validation + n_test]:
            family_splits[family] = "test"
        for family in families[n_dev + n_validation + n_test :]:
            family_splits[family] = "dev"
    assigned: list[ScenarioRecord] = []
    for record in records:
        validate_record_gold(record)
        assigned.append(
            ScenarioRecord(
                scenario_id=record.scenario_id,
                template_family=record.template_family,
                split=family_splits[record.template_family],
                category=record.category,
                language_variant=record.language_variant,
                text=record.text,
                gold=record.gold,
                notes=record.notes,
                metadata=record.metadata,
            )
        )
    return assigned


def _file_sha256(path: Path) -> str:
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def _render_review_markdown(
    records: Sequence[ScenarioRecord],
    *,
    seed: int,
    splits: dict[str, list[ScenarioRecord]],
) -> str:
    lines = [
        "# Synthetic Emergency Scenario Dataset Review Notes",
        "",
        f"- Generator seed: `{seed}`",
        "- Generator: `scripts/generate_scenarios.py`",
        "- Synthetic only: yes (no real patient data, no PII patterns)",
        "- Split policy: grouped by `template_family`; a family never crosses splits",
        "- Training split is named `dev` (matches `scripts/validate_data.py`)",
        "",
        "## Counts",
        "",
        "| Category | " + " | ".join(SPLITS) + " | Total |",
        "|---|" + "---:|" * (len(SPLITS) + 1),
    ]
    for category in CATEGORIES:
        counts = [
            sum(1 for r in splits.get(split, []) if r.category == category)
            for split in SPLITS
        ]
        total = sum(counts)
        lines.append(
            f"| {category} | " + " | ".join(str(c) for c in counts) + f" | {total} |"
        )
    lines.extend(
        [
            "",
            "## Language Variants",
            "",
            "| Language | Count |",
            "|---|---:|",
        ]
    )
    for language in LANGUAGES:
        lines.append(
            f"| {language} | {sum(1 for r in records if r.language_variant == language)} |"  # noqa: E501
        )
    lines.extend(
        [
            "",
            "## Review Procedure",
            "",
            "1. Run the generator with the fixed seed and verify split hashes in `splits.json`.",  # noqa: E501
            "2. Sample at least 20 records per split and check text/gold consistency (location, "  # noqa: E501
            "age, symptoms, consciousness, breathing, missing_fields).",
            "3. Check that ambiguous, incomplete, negated, and contradictory families are "  # noqa: E501
            "represented and that template families do not cross splits.",
            "4. Record reviewer name/date and any changes below before evaluation use.",
            "",
            "## Review Status",
            "",
            "- [ ] Second-member human review completed",
            "- [ ] Gold labels verified against `docs/10_NLP_EXTRACTION.md`",
            "- [ ] Split frozen (hash recorded in `data/scenarios/splits.json`)",
            "",
            "Known limitations: scenarios are synthetic and template-driven; Banglish spelling "  # noqa: E501
            "variants are a fixed documented pool, not a full transliteration model; ambiguous "  # noqa: E501
            "and contradictory records intentionally include unknown/conflicting information.",  # noqa: E501
            "",
        ]
    )
    return "\n".join(lines)


def write_all_splits(
    records: Sequence[ScenarioRecord],
    out_dir: Path,
    *,
    seed: int = DEFAULT_SEED,
) -> dict[str, Any]:
    """Assign splits, write all split JSONL files, splits.json and REVIEW.md."""
    assigned = assign_splits(records, seed=seed)
    grouped: dict[str, list[ScenarioRecord]] = {split: [] for split in SPLITS}
    for record in assigned:
        grouped[record.split].append(record)
    files: dict[str, str] = {}
    file_hashes: dict[str, str] = {}
    for split in SPLITS:
        path = write_scenarios(grouped[split], out_dir, split_name=split)
        files[split] = path.relative_to(out_dir).as_posix()
        file_hashes[split] = _file_sha256(path)
    payload: dict[str, Any] = {
        "seed": seed,
        "synthetic": True,
        "split_policy": "template_family_grouped_no_leakage",
        "training_split_name": "dev",
        "splits": list(SPLITS),
        "counts": {split: len(grouped[split]) for split in SPLITS},
        "total": len(assigned),
        "files": files,
        "file_sha256": file_hashes,
        "split_hashes": {split: split_hash(grouped[split]) for split in SPLITS},
        "families": {
            split: sorted({r.template_family for r in grouped[split]})
            for split in SPLITS
        },
    }
    (out_dir / "splits.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (out_dir / "REVIEW.md").write_text(
        _render_review_markdown(records, seed=seed, splits=grouped),
        encoding="utf-8",
    )
    return payload


def split_hash(records: Sequence[ScenarioRecord]) -> str:
    """Return a stable SHA-256 hash of the serialized records."""
    hasher = hashlib.sha256()
    for record in records:
        hasher.update(
            json.dumps(record.to_dict(), ensure_ascii=False, sort_keys=True).encode(
                "utf-8"
            )
        )
        hasher.update(b"\n")
    return "sha256:" + hasher.hexdigest()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Generate deterministic synthetic emergency scenarios."
    )
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--count", type=int, default=DEFAULT_COUNT)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    records = generate_scenarios(count=args.count, seed=args.seed)
    payload = write_all_splits(records, args.out, seed=args.seed)
    print(f"Generated {payload['total']} scenarios in {args.out}")
    print(f"seed={args.seed} counts={payload['counts']}")
    for split in SPLITS:
        print(f"  {split}: {payload['file_sha256'][split]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
