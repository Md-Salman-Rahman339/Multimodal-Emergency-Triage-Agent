"""Tests for deterministic multilingual regex extraction."""

from __future__ import annotations

from pathlib import Path

import pytest

from triage.core.enums import Breathing, Consciousness, ExtractionMethod
from triage.nlp import RegexExtractor, extract_fields


def test_fell_down_does_not_imply_unconsciousness() -> None:
    result = extract_fields("He fell down.")
    assert result.fields.consciousness is Consciousness.UNKNOWN
    assert result.fields.breathing is Breathing.UNKNOWN
    assert result.fields.reported_symptoms == []
    assert result.fields.age_years is None
    assert result.fields.location_node_id is None
    assert "consciousness" in result.fields.missing_fields


def test_explicit_unconsciousness_and_negated_unconsciousness() -> None:
    unconscious = extract_fields("He is unconscious.")
    assert unconscious.fields.consciousness is Consciousness.UNCONSCIOUS
    negated = extract_fields("He is not unconscious.")
    assert negated.fields.consciousness is Consciousness.CONSCIOUS
    bangla = extract_fields("রোগী অচেতন নন।")
    assert bangla.fields.consciousness is Consciousness.UNCONSCIOUS
    bangla_negated = extract_fields("রোগী অচেতন নয়।")
    assert bangla_negated.fields.consciousness is Consciousness.CONSCIOUS
    banglish_negated = extract_fields("rogir ogyan na")
    assert banglish_negated.fields.consciousness is Consciousness.CONSCIOUS


def test_bangla_unknown_age_remains_unknown() -> None:
    result = extract_fields("বাবার বয়স জানা নেই।")
    assert result.fields.age_years is None
    assert "age_years" in result.fields.missing_fields


def test_bangla_negated_breathing_difficulty_is_not_difficult() -> None:
    result = extract_fields("শ্বাস নিতে কষ্ট হচ্ছে না।")
    assert result.fields.breathing is Breathing.NORMAL
    assert result.fields.breathing is not Breathing.DIFFICULT
    assert result.fields.breathing is not Breathing.ABSENT
    assert "breathing_difficulty" not in result.fields.reported_symptoms


def test_positive_breathing_statuses_and_negated_normal() -> None:
    assert extract_fields("শ্বাস নিতে কষ্ট হচ্ছে।").fields.breathing is Breathing.DIFFICULT
    assert extract_fields("শ্বাস নেই।").fields.breathing is Breathing.ABSENT
    assert extract_fields("শ্বাস স্বাভাবিক।").fields.breathing is Breathing.NORMAL
    assert extract_fields("শ্বাস স্বাভাবিক নয়।").fields.breathing is Breathing.DIFFICULT
    assert (
        extract_fields("no difficulty breathing").fields.breathing is Breathing.NORMAL
    )
    assert extract_fields("is not breathing").fields.breathing is Breathing.ABSENT


def test_bangla_banglish_english_symptoms_and_location_aliases() -> None:
    bangla = extract_fields(
        "মিরপুর ১০ এ একজন ৬৫ বছরের মানুষের বুকে ব্যথা এবং শ্বাস নিতে কষ্ট হচ্ছে।"
    )
    assert bangla.fields.location_text == "মিরপুর ১০"
    assert bangla.fields.location_node_id == "mirpur_10"
    assert bangla.fields.age_years == 65
    assert bangla.fields.reported_symptoms == ["chest_pain", "breathing_difficulty"]
    assert bangla.fields.breathing is Breathing.DIFFICULT

    banglish = extract_fields(
        "Dhanmondi 27 e buke betha, boyosh 62, socheton ache, shash normal."
    )
    assert banglish.fields.location_node_id == "dhanmondi_27"
    assert banglish.fields.age_years == 62
    assert banglish.fields.reported_symptoms == ["chest_pain"]
    assert banglish.fields.consciousness is Consciousness.CONSCIOUS
    assert banglish.fields.breathing is Breathing.NORMAL

    english = extract_fields(
        "Emergency at Mohakhali: 34 years old man with bleeding and fracture, "
        "conscious, breathing is normal."
    )
    assert english.fields.location_node_id == "mohakhali"
    assert english.fields.age_years == 34
    assert english.fields.reported_symptoms == ["bleeding", "fracture"]
    assert english.fields.consciousness is Consciousness.CONSCIOUS


def test_symptom_negation_uncertainty_and_no_fabrication() -> None:
    negated = extract_fields("বুকে ব্যথা নেই।")
    assert negated.fields.reported_symptoms == []
    negated_en = extract_fields("No chest pain and no difficulty breathing.")
    assert negated_en.fields.reported_symptoms == []
    uncertain = extract_fields("Not sure, maybe fever, location unknown.")
    assert uncertain.fields.reported_symptoms == ["fever"]
    assert uncertain.raw_output is not None
    assert uncertain.raw_output["uncertainty_detected"] is True
    assert uncertain.fields.location_node_id is None


def test_conflicting_statements_are_flagged_and_severe_value_kept() -> None:
    consciousness = extract_fields("The patient is conscious and unconscious.")
    assert consciousness.fields.consciousness is Consciousness.UNCONSCIOUS
    assert "conflict:consciousness" in consciousness.errors
    breathing = extract_fields("Breathing is normal and difficulty breathing.")
    assert breathing.fields.breathing is Breathing.DIFFICULT
    assert "conflict:breathing" in breathing.errors
    age = extract_fields("Age 25 years old, also age 60.")
    assert age.fields.age_years is None
    assert "conflict:age" in age.errors
    location = extract_fields("Problem near Mirpur 10 and Dhanmondi 27.")
    assert "conflict:location" in location.errors
    symptom_conflict = extract_fields(
        "Chest pain is present and no chest pain."
    )
    assert "conflict:symptom:chest_pain" in symptom_conflict.errors


def test_age_validation_and_extraction_method() -> None:
    result = extract_fields("Age 150 patient with fever.")
    assert result.fields.age_years is None
    assert "invalid_age" in result.errors
    assert result.errors
    normal = extract_fields("Age 45, fever, headache.")
    assert normal.fields.extraction_method is ExtractionMethod.REGEX
    assert normal.fields.age_years == 45
    assert normal.fields.confidence is None


def test_missing_fields_are_derived_from_final_values() -> None:
    empty = extract_fields("")
    assert empty.fields.missing_fields == [
        "location",
        "reported_symptoms",
        "age_years",
        "consciousness",
        "breathing",
    ]
    full = extract_fields(
        "Mirpur 10, age 40, chest pain, conscious, breathing is normal."
    )
    assert full.fields.missing_fields == []
    assert full.fields.location_node_id == "mirpur_10"


def test_regex_extractor_class_and_custom_alias_path(tmp_path: Path) -> None:
    custom = tmp_path / "aliases.json"
    custom.write_text(
        '{"aliases": {"test place": "mirpur_10"}}', encoding="utf-8"
    )
    extractor = RegexExtractor(aliases_path=custom)
    result = extractor.extract("Pain at test place, fever.")
    assert result.fields.location_node_id == "mirpur_10"
    assert result.fields.location_text == "test place"


def test_uncertainty_patterns_bangla_and_banglish() -> None:
    bangla = extract_fields("জানি না, হয়তো জ্বর।")
    assert bangla.raw_output is not None
    assert bangla.raw_output["uncertainty_detected"] is True
    banglish = extract_fields("janina, hoyto jor")
    assert banglish.raw_output is not None
    assert banglish.raw_output["uncertainty_detected"] is True


@pytest.mark.parametrize(
    ("text", "expected_code"),
    [
        ("বুকে ব্যথা", "chest_pain"),
        ("buke byatha", "chest_pain"),
        ("chest tightness", "chest_pain"),
        ("মাথা ঘুরছে", "dizziness"),
        ("matha ghurche", "dizziness"),
        ("হাড় ভেঙেছে", "fracture"),
        ("har bhengeche", "fracture"),
        ("পেটে ব্যথা", "abdominal_pain"),
        ("pete betha", "abdominal_pain"),
    ],
)
def test_symptom_variants_map_to_canonical_codes(
    text: str, expected_code: str
) -> None:
    assert expected_code in extract_fields(text).fields.reported_symptoms
