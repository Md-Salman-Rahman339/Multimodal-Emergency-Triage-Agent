"""Tests for the synthetic dataset validation script."""

from __future__ import annotations

import csv
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
VALIDATE_SCRIPT = REPO_ROOT / "scripts" / "validate_data.py"

NODE_COLUMNS = ("node_id", "name", "area", "latitude", "longitude")
EDGE_COLUMNS = (
    "source_node_id",
    "target_node_id",
    "distance_km",
    "travel_time_min",
    "bidirectional",
    "street_name",
)
AMBULANCE_COLUMNS = (
    "ambulance_id",
    "call_sign",
    "status",
    "node_id",
    "vehicle_type",
    "crew_count",
    "speed_kmph",
    "equipment",
    "fuel_pct",
)
HOSPITAL_COLUMNS = (
    "hospital_id",
    "name",
    "node_id",
    "ed_active",
    "capacity",
    "ed_beds_free",
    "status",
    "latitude",
    "longitude",
    "notes",
)
FACILITY_COLUMNS = ("hospital_id", "facility_name", "available")


def _write_csv(path: Path, columns: tuple[str, ...], rows: list[list[object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(columns)
        writer.writerows(rows)


def _write_jsonl(path: Path, records: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [json.dumps(record, ensure_ascii=False) for record in records]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _gold(**overrides: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "location_text": "Mirpur 10",
        "location_node_id": "n1",
        "reported_symptoms": ["chest_pain"],
        "age_years": None,
        "consciousness": "unknown",
        "breathing": "unknown",
        "missing_fields": ["age_years", "consciousness", "breathing"],
    }
    data.update(overrides)
    return data


def _scenario(
    *,
    scenario_id: str = "txt-cardiac-0001",
    family: str = "cardiac_chest_pain_family_a",
    split: str = "dev",
    category: str = "cardiac",
    language_variant: str = "bangla",
    text: str = "Synthetic Bangla emergency scenario for validation one.",
    gold: dict[str, Any] | None = None,
    synthetic: object = True,
    notes: str = "Synthetic only.",
) -> dict[str, Any]:
    return {
        "scenario_id": scenario_id,
        "template_family": family,
        "split": split,
        "category": category,
        "language_variant": language_variant,
        "text": text,
        "gold": _gold() if gold is None else gold,
        "synthetic": synthetic,
        "notes": notes,
    }


def _make_valid_data(root: Path) -> Path:
    graph = root / "graph"
    protocols = root / "protocols"
    scenarios = root / "scenarios"
    protocols.mkdir(parents=True, exist_ok=True)

    _write_csv(
        graph / "nodes.csv",
        NODE_COLUMNS,
        [
            ["n1", "Synthetic Origin", "North", 23.8000, 90.3600],
            ["n2", "Synthetic Hospital A", "Central", 23.8100, 90.3700],
            ["n3", "Synthetic Hospital B", "South", 23.7900, 90.3500],
            ["n4", "Synthetic Base", "West", 23.7700, 90.3400],
        ],
    )
    _write_csv(
        graph / "edges.csv",
        EDGE_COLUMNS,
        [
            ["n1", "n2", 2.4, 6.5, 1, "Synthetic Road A"],
            ["n1", "n3", 1.5, 4.0, 1, "Synthetic Road B"],
            ["n1", "n4", 1.0, 3.0, 1, "Synthetic Road C"],
            ["n3", "n4", 2.0, 5.0, 1, "Synthetic Road D"],
        ],
    )
    _write_csv(
        graph / "ambulances.csv",
        AMBULANCE_COLUMNS,
        [
            [
                "amb-001",
                "AMB-001",
                "available",
                "n4",
                "advanced",
                3,
                42.5,
                '["oxygen","defibrillator"]',
                80,
            ],
            [
                "amb-002",
                "AMB-002",
                "busy",
                "n1",
                "basic",
                2,
                35.0,
                "oxygen|bandage",
                60,
            ],
            ["amb-003", "AMB-003", "offline", "n2", "cardiac", 4, 50.0, "[]", 40],
            [
                "amb-004",
                "AMB-004",
                "maintenance",
                "n3",
                "advanced",
                3,
                45.0,
                "oxygen",
                10,
            ],
        ],
    )
    _write_csv(
        graph / "hospitals.csv",
        HOSPITAL_COLUMNS,
        [
            [
                "hosp-001",
                "Synthetic Hospital A",
                "n2",
                1,
                12,
                5,
                "open",
                23.81,
                90.37,
                "Synthetic facility only.",
            ],
            [
                "hosp-002",
                "Synthetic Hospital B",
                "n3",
                1,
                8,
                0,
                "diversion",
                "",
                "",
                "",
            ],
        ],
    )
    _write_csv(
        graph / "hospital_facilities.csv",
        FACILITY_COLUMNS,
        [
            ["hosp-001", "er_basic", 1],
            ["hosp-001", "cardiac_care", 0],
            ["hosp-002", "er_basic", 1],
        ],
    )
    _write_jsonl(
        scenarios / "text" / "seed_cases.jsonl",
        [
            _scenario(),
            _scenario(
                scenario_id="txt-road-0001",
                family="road_accident_family_a",
                split="test",
                category="road_accident",
                language_variant="banglish",
                text="Synthetic road accident description for validation two.",
                gold=_gold(
                    location_text="Motijheel",
                    location_node_id="n2",
                    reported_symptoms=["bleeding", "fracture"],
                    age_years=45,
                    consciousness="conscious",
                    breathing="normal",
                    missing_fields=[],
                ),
            ),
        ],
    )
    (scenarios / "splits.json").write_text(
        json.dumps({"note": "synthetic validation fixture only"}),
        encoding="utf-8",
    )

    markdown_content = (
        "# Synthetic Chest Pain Reference\n\n"
        "Synthetic educational content for validation only.\n"
    )
    markdown_path = protocols / "chest_pain_reference.md"
    markdown_path.write_text(markdown_content, encoding="utf-8")
    checksum = hashlib.sha256(markdown_path.read_bytes()).hexdigest()
    provenance = [
        {
            "doc_id": "chest_pain_reference",
            "title": "Synthetic Chest Pain Reference",
            "source_name": "Synthetic academic corpus",
            "source_url": None,
            "license_or_permission": "Synthetic educational material",
            "approval_status": "approved",
            "checksum": checksum,
            "notes": "Synthetic only.",
        }
    ]
    (protocols / "provenance.json").write_text(
        json.dumps(provenance, indent=2), encoding="utf-8"
    )
    return root


def _run_validator(data_dir: Path) -> subprocess.CompletedProcess[str]:
    environment = os.environ.copy()
    existing_pythonpath = environment.get("PYTHONPATH")
    src_path = str(REPO_ROOT / "src")
    environment["PYTHONPATH"] = (
        f"{src_path}{os.pathsep}{existing_pythonpath}"
        if existing_pythonpath
        else src_path
    )
    return subprocess.run(
        [
            sys.executable,
            str(VALIDATE_SCRIPT),
            "--data-dir",
            str(data_dir),
        ],
        cwd=str(REPO_ROOT),
        env=environment,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


def test_valid_synthetic_dataset_passes(tmp_path: Path) -> None:
    data_dir = _make_valid_data(tmp_path / "data")

    result = _run_validator(data_dir)

    assert result.returncode == 0, result.stderr
    assert "Data validation passed." in result.stdout
    assert "nodes: 4" in result.stdout
    assert "edges: 4" in result.stdout
    assert "ambulances: 4" in result.stdout
    assert "hospitals: 2" in result.stdout
    assert "hospital_facilities: 3" in result.stdout
    assert "protocol_documents: 1" in result.stdout
    assert "scenarios: 2" in result.stdout
    assert "warning:" not in result.stderr


def test_missing_required_files_are_reported(tmp_path: Path) -> None:
    empty_data = tmp_path / "empty-data"
    empty_data.mkdir()

    result = _run_validator(empty_data)

    assert result.returncode != 0
    assert "graph/nodes.csv: missing required file" in result.stderr
    assert "graph/edges.csv: missing required file" in result.stderr
    assert "graph/ambulances.csv: missing required file" in result.stderr
    assert "protocols/provenance.json: missing required file" in result.stderr
    assert "scenarios/text: missing required directory" in result.stderr
    assert "Validation failed:" in result.stderr


def test_scenario_schema_gold_and_pii_errors(tmp_path: Path) -> None:
    data_dir = _make_valid_data(tmp_path / "data")
    scenarios_file = data_dir / "scenarios" / "text" / "seed_cases.jsonl"
    records = [
        _scenario(
            scenario_id="txt-bad-0001",
            family="bad_family",
            split="train",
            category="cardiac_arrest",
            synthetic=False,
            text="Synthetic invalid schema scenario.",
            gold=_gold(
                location_node_id="missing-node",
                age_years=121,
                consciousness="coma",
                breathing="fast",
                missing_fields=["location"],
            ),
        ),
        _scenario(
            scenario_id="txt-pii-0001",
            family="pii_family",
            text="Call 01712345678 or email person@example.com for synthetic test.",
        ),
        _scenario(
            scenario_id="txt-mismatch-0001",
            family="mismatch_family",
            text="Synthetic mismatch scenario.",
            gold=_gold(
                location_text="Mirpur 10",
                location_node_id="n1",
                reported_symptoms=["chest_pain"],
                age_years=45,
                consciousness="conscious",
                breathing="normal",
                missing_fields=["age_years"],
            ),
        ),
    ]
    _write_jsonl(scenarios_file, records)
    with scenarios_file.open("a", encoding="utf-8") as handle:
        handle.write("{not valid json\n")

    result = _run_validator(data_dir)

    assert result.returncode != 0
    assert "synthetic must be true" in result.stderr
    assert "invalid split 'train'" in result.stderr
    assert "invalid category 'cardiac_arrest'" in result.stderr
    assert "gold.location_node_id 'missing-node' not found in nodes" in result.stderr
    assert (
        "gold.age_years must be an integer between 0 and 120 or null" in result.stderr
    )
    assert "gold.consciousness has an invalid value" in result.stderr
    assert "gold.breathing has an invalid value" in result.stderr
    assert "gold.missing_fields mismatch" in result.stderr
    assert "prohibited phone-like number detected in text" in result.stderr
    assert "prohibited email address detected in text" in result.stderr
    assert "invalid JSON" in result.stderr
    assert "01712345678" not in result.stderr
    assert "person@example.com" not in result.stderr


def test_scenario_split_leakage_and_duplicate_text(tmp_path: Path) -> None:
    data_dir = _make_valid_data(tmp_path / "data")
    scenarios_file = data_dir / "scenarios" / "text" / "seed_cases.jsonl"
    duplicate_text = "Synthetic duplicate text for leakage validation."
    _write_jsonl(
        scenarios_file,
        [
            _scenario(
                scenario_id="txt-a",
                family="family_x",
                split="dev",
                text=duplicate_text,
            ),
            _scenario(
                scenario_id="txt-b",
                family="family_x",
                split="test",
                text=duplicate_text,
            ),
            _scenario(
                scenario_id="txt-c",
                family="family_y",
                split="dev",
                text="Synthetic unique scenario text.",
            ),
        ],
    )

    result = _run_validator(data_dir)

    assert result.returncode != 0
    assert "template_family 'family_x' appears across splits" in result.stderr
    assert "duplicate text across splits" in result.stderr


def test_scenario_duplicate_within_split_and_ids(tmp_path: Path) -> None:
    data_dir = _make_valid_data(tmp_path / "data")
    scenarios_file = data_dir / "scenarios" / "text" / "seed_cases.jsonl"
    shared_text = "Synthetic duplicate within dev split."
    _write_jsonl(
        scenarios_file,
        [
            _scenario(
                scenario_id="txt-dup",
                family="family_one",
                split="dev",
                text=shared_text,
            ),
            _scenario(
                scenario_id="txt-dup",
                family="family_two",
                split="dev",
                text=shared_text,
            ),
        ],
    )

    result = _run_validator(data_dir)

    assert result.returncode != 0
    assert "duplicate scenario_id 'txt-dup'" in result.stderr
    assert "duplicate text within split" in result.stderr


def test_graph_edge_and_connectivity_errors(tmp_path: Path) -> None:
    data_dir = _make_valid_data(tmp_path / "data")
    _write_csv(
        data_dir / "graph" / "edges.csv",
        EDGE_COLUMNS,
        [
            ["n1", "n2", 2.4, 6.5, 1, "Synthetic Road A"],
            ["n1", "n1", 2.0, 5.0, 1, "Self Loop"],
            ["n3", "n4", -1.0, 5.0, 1, "Negative Road"],
            ["n1", "n2", 3.0, 6.0, 1, "Duplicate Road"],
            ["n1", "missing", 2.0, 5.0, 1, "Missing Node Road"],
            ["n3", "n4", 100.0, 1.0, 1, "Implausible Speed Road"],
        ],
    )

    result = _run_validator(data_dir)

    assert result.returncode != 0
    assert "edge must not be a self-loop" in result.stderr
    assert "duplicate edge" in result.stderr
    assert "unknown target_node_id 'missing'" in result.stderr
    assert "distance_km must be > 0" in result.stderr
    assert "travel_time_min inconsistent with distance_km" in result.stderr
    assert "graph is not connected" in result.stderr


def test_ambulance_hospital_and_facility_errors(tmp_path: Path) -> None:
    data_dir = _make_valid_data(tmp_path / "data")
    _write_csv(
        data_dir / "graph" / "ambulances.csv",
        AMBULANCE_COLUMNS,
        [
            [
                "amb-001",
                "AMB-001",
                "available",
                "n4",
                "advanced",
                3,
                42.5,
                "oxygen",
                80,
            ],
            ["amb-002", "AMB-001", "invalid", "n1", "basic", 2, 35.0, "oxygen", 80],
            [
                "amb-003",
                "AMB-003",
                "available",
                "missing",
                "flying",
                -1,
                0.0,
                "x|y",
                101,
            ],
        ],
    )
    _write_csv(
        data_dir / "graph" / "hospitals.csv",
        HOSPITAL_COLUMNS,
        [
            ["hosp-001", "Hospital A", "n2", 1, 5, 8, "open", 91.0, 90.37, ""],
            ["hosp-002", "Hospital B", "n2", 1, 5, 2, "invalid", "", "", ""],
        ],
    )
    _write_csv(
        data_dir / "graph" / "hospital_facilities.csv",
        FACILITY_COLUMNS,
        [
            ["hosp-001", "er_basic", 1],
            ["hosp-001", "er_basic", 0],
            ["unknown-hosp", "er_basic", "maybe"],
        ],
    )

    result = _run_validator(data_dir)

    assert result.returncode != 0
    assert "invalid ambulance status 'invalid'" in result.stderr
    assert "missing required ambulance status coverage" in result.stderr
    assert "duplicate call_sign 'AMB-001'" in result.stderr
    assert "unknown node_id 'missing'" in result.stderr
    assert "invalid vehicle_type 'flying'" in result.stderr
    assert "crew_count must be >= 0" in result.stderr
    assert "fuel_pct must be between 0 and 100" in result.stderr
    assert "ed_beds_free must not exceed capacity" in result.stderr
    assert "duplicate hospital node_id 'n2'" in result.stderr
    assert "invalid hospital status 'invalid'" in result.stderr
    assert "latitude must be between -90 and 90" in result.stderr
    assert "duplicate facility 'er_basic'" in result.stderr
    assert "unknown hospital_id 'unknown-hosp'" in result.stderr
    assert "available must be 0/1 or true/false" in result.stderr


def test_protocol_provenance_and_pii_errors(tmp_path: Path) -> None:
    data_dir = _make_valid_data(tmp_path / "data")
    protocols = data_dir / "protocols"
    (protocols / "orphan.md").write_text(
        "# Orphan Protocol\n\nSynthetic document without provenance.\n",
        encoding="utf-8",
    )
    leaked_markdown = protocols / "chest_pain_reference.md"
    leaked_markdown.write_text(
        "# Synthetic Protocol\n\nContact synthetic.leak@example.com.\n",
        encoding="utf-8",
    )
    provenance = [
        {
            "doc_id": "chest_pain_reference",
            "title": "Synthetic Chest Pain Reference",
            "source_name": "Synthetic academic corpus",
            "source_url": "ftp://invalid.example.test/source",
            "approval_status": "pending",
            "checksum": "0" * 64,
        },
        {
            "doc_id": "missing_document",
            "title": "Missing Document",
            "source_name": "Synthetic academic corpus",
            "license_or_permission": "Synthetic educational material",
            "approval_status": "approved",
            "checksum": "synthetic-checksum",
        },
    ]
    (protocols / "provenance.json").write_text(json.dumps(provenance), encoding="utf-8")

    result = _run_validator(data_dir)

    assert result.returncode != 0
    assert "license_or_permission must be a non-empty string" in result.stderr
    assert "invalid approval_status 'pending'" in result.stderr
    assert "source_url must be a valid http(s) URL" in result.stderr
    assert "checksum does not match document content" in result.stderr
    assert "prohibited email address detected in document text" in result.stderr
    assert (
        "no matching Markdown document for doc_id 'missing_document'" in result.stderr
    )
    assert "protocol document has no provenance entry" in result.stderr
    assert "synthetic.leak@example.com" not in result.stderr


def test_protocol_object_mapping_and_checksum_warning(tmp_path: Path) -> None:
    data_dir = _make_valid_data(tmp_path / "data")
    protocols = data_dir / "protocols"
    document = protocols / "protocol_mapped.md"
    document.write_text(
        "# Synthetic Mapped Protocol\n\nSynthetic content only.\n",
        encoding="utf-8",
    )
    checksum = hashlib.sha256(document.read_bytes()).hexdigest()
    mapped = {
        "protocol_mapped": {
            "title": "Synthetic Mapped Protocol",
            "source_name": "Synthetic academic corpus",
            "source_url": "https://example.test/synthetic-source",
            "license_or_permission": "Synthetic educational material",
            "approval_status": "approved",
            "checksum": f"sha256:{checksum}",
        }
    }
    (protocols / "provenance.json").write_text(json.dumps(mapped), encoding="utf-8")
    (protocols / "chest_pain_reference.md").unlink()

    result = _run_validator(data_dir)

    assert result.returncode == 0, result.stderr
    assert "protocol_documents: 1" in result.stdout
