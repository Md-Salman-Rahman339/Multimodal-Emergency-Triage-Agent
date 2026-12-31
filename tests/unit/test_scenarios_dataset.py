"""Tests for the synthetic emergency scenario dataset and leakage prevention."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from collections import Counter
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from triage.core.enums import Breathing, Consciousness

REPO_ROOT = Path(__file__).resolve().parents[2]
SCENARIOS_DIR = REPO_ROOT / "data" / "scenarios"
GENERATOR_PATH = REPO_ROOT / "scripts" / "generate_scenarios.py"
VALIDATOR_PATH = REPO_ROOT / "scripts" / "validate_data.py"

CATEGORIES = {
    "road_accident",
    "cardiac",
    "breathing",
    "injury",
    "unconscious",
    "minor",
    "incomplete",
}
LANGUAGES = {"bangla", "banglish", "english"}
SPLITS = ("dev", "validation", "test")
ALLOWED_SYMPTOMS = {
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


def _load_module(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _load_records() -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for split in SPLITS:
        path = SCENARIOS_DIR / "text" / f"{split}.jsonl"
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                records.append(json.loads(line))
    return records


def _expected_missing(gold: dict[str, Any]) -> list[str]:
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


def test_dataset_has_200_scenarios_with_seven_categories_and_three_languages() -> None:
    records = _load_records()
    assert len(records) == 200
    counts = Counter(r["category"] for r in records)
    assert set(counts) == CATEGORIES
    assert all(count >= 10 for count in counts.values())
    language_counts = Counter(r["language_variant"] for r in records)
    assert set(language_counts) == LANGUAGES
    assert all(count >= 40 for count in language_counts.values())


def test_dataset_schema_gold_labels_and_missing_fields_are_consistent() -> None:
    records = _load_records()
    for record in records:
        assert record["synthetic"] is True
        assert record["scenario_id"]
        assert record["template_family"]
        assert record["split"] in SPLITS
        assert record["category"] in CATEGORIES
        assert record["language_variant"] in LANGUAGES
        assert isinstance(record["text"], str) and record["text"].strip()
        gold = record["gold"]
        required = {
            "location_text",
            "location_node_id",
            "reported_symptoms",
            "age_years",
            "consciousness",
            "breathing",
            "missing_fields",
        }
        assert required <= set(gold)
        assert set(gold["reported_symptoms"]) <= ALLOWED_SYMPTOMS
        assert gold["consciousness"] in {c.value for c in Consciousness}
        assert gold["breathing"] in {b.value for b in Breathing}
        assert gold["missing_fields"] == _expected_missing(gold)
        age = gold["age_years"]
        assert age is None or (isinstance(age, int) and 0 <= age <= 120)
        if gold["location_text"] is not None:
            assert gold["location_text"] in record["text"]


def test_splits_have_no_template_family_or_text_leakage() -> None:
    records = _load_records()
    family_splits: dict[str, set[str]] = {}
    seen_texts: dict[str, str] = {}
    for record in records:
        family_splits.setdefault(record["template_family"], set()).add(record["split"])
        text = record["text"]
        assert text not in seen_texts, f"duplicate text across records: {text!r}"
        seen_texts[text] = record["split"]
    for family, splits in family_splits.items():
        assert len(splits) == 1, f"family {family!r} leaks across {splits}"
    assert all(len({r["split"] for r in records if r["category"] == c}) == 3 for c in CATEGORIES)


def test_dataset_split_manifest_hashes_match_files() -> None:
    manifest = json.loads((SCENARIOS_DIR / "splits.json").read_text(encoding="utf-8"))
    assert manifest["seed"] == 20261228
    assert manifest["synthetic"] is True
    assert manifest["total"] == 200
    assert manifest["counts"] == {"dev": 138, "validation": 30, "test": 32}
    for split in SPLITS:
        path = SCENARIOS_DIR / manifest["files"][split]
        assert path.is_file()
        assert manifest["file_sha256"][split] == (
            "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()
        )
        assert manifest["split_hashes"][split].startswith("sha256:")
    assert (SCENARIOS_DIR / "REVIEW.md").is_file()
    assert "Second-member human review" in (SCENARIOS_DIR / "REVIEW.md").read_text(
        encoding="utf-8"
    )


def test_dataset_contains_spelling_variants_incomplete_ambiguous_and_contradictory() -> None:
    records = _load_records()
    families = {r["template_family"] for r in records}
    assert any("minimal" in family for family in families)
    assert any("ambiguous" in family for family in families)
    assert any("contradictory" in family for family in families)
    assert any(r["gold"]["location_node_id"] is None for r in records)
    assert any(r["gold"]["consciousness"] == "unknown" for r in records)
    assert any(r["gold"]["breathing"] == "unknown" for r in records)
    assert any(r["gold"]["age_years"] is None for r in records)
    # Bangla and Banglish spelling variations are represented by text content.
    banglish = [r["text"] for r in records if r["language_variant"] == "banglish"]
    assert any("betha" in text or "kosto" in text for text in banglish)
    bangla = [r["text"] for r in records if r["language_variant"] == "bangla"]
    assert any("শ্বাসকষ্ট" in text or "বুক জ্বালাপোড়া" in text for text in bangla)


def test_generator_is_deterministic_and_reproduces_repository_hashes(
    tmp_path: Path,
) -> None:
    generator = _load_module("m2_generate_scenarios_test", GENERATOR_PATH)
    first = generator.generate_scenarios(count=200, seed=20261228)
    second = generator.generate_scenarios(count=200, seed=20261228)
    assert [r.to_dict() for r in first] == [r.to_dict() for r in second]
    payload = generator.write_all_splits(first, tmp_path, seed=20261228)
    repository = json.loads((SCENARIOS_DIR / "splits.json").read_text(encoding="utf-8"))
    assert payload["counts"] == repository["counts"]
    assert payload["file_sha256"] == repository["file_sha256"]


def test_repository_dataset_passes_validate_data_script() -> None:
    validator = _load_module("m2_validate_data_test", VALIDATOR_PATH)
    report = validator.validate_dataset(REPO_ROOT / "data")
    errors = [e for e in report.errors if not e.startswith("protocols/")]
    assert errors == []
    assert report.counts["scenarios"] == 200
