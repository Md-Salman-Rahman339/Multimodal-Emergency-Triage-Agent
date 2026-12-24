"""Validate synthetic datasets before seeding or evaluation.

Checks documented in ``docs/08_DATASET_DESIGN.md``: scenario JSONL schema and
gold/missing-field consistency, split-family leakage, duplicate text, graph
connectivity, resource CSV integrity, protocol provenance and prohibited PII-like
patterns. The validator never modifies data; it exits non-zero when errors exist.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
import sys
from collections import deque
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from triage.core.enums import (
    AmbulanceStatus,
    Breathing,
    Consciousness,
    HospitalStatus,
    VehicleType,
)

SCENARIO_CATEGORIES = frozenset(
    {
        "road_accident",
        "cardiac",
        "breathing",
        "injury",
        "unconscious",
        "minor",
        "incomplete",
    }
)
SCENARIO_SPLITS = frozenset({"dev", "validation", "test"})
MISSING_FIELD_KEYS = (
    "location",
    "reported_symptoms",
    "age_years",
    "consciousness",
    "breathing",
)
APPROVAL_STATUSES = frozenset({"approved", "draft", "rejected"})
AMBULANCE_STATUS_VALUES = frozenset(member.value for member in AmbulanceStatus)
HOSPITAL_STATUS_VALUES = frozenset(member.value for member in HospitalStatus)
VEHICLE_TYPE_VALUES = frozenset(member.value for member in VehicleType)
CONSCIOUSNESS_VALUES = frozenset(member.value for member in Consciousness)
BREATHING_VALUES = frozenset(member.value for member in Breathing)

PII_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "phone-like number",
        re.compile(r"(?<!\d)(?:\+?880|0)1[3-9]\d{8}(?!\d)"),
    ),
    (
        "email address",
        re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
    ),
    (
        "long identification-number-like value",
        re.compile(r"(?<!\d)(?:\d{10}|\d{13}|\d{17})(?!\d)"),
    ),
)

_SHA256_MARKER = re.compile(r"(?i)^(?:sha256:)?[0-9a-f]{64}$")


@dataclass
class ValidationReport:
    """Collected validation errors, warnings and dataset counts."""

    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    counts: dict[str, int] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return not self.errors


class DatasetValidator:
    """Run all dataset validation rules against a data directory."""

    def __init__(self, data_dir: Path) -> None:
        self.data_dir = data_dir
        self._errors: list[str] = []
        self._warnings: list[str] = []
        self._counts: dict[str, int] = {}
        self._node_ids: set[str] = set()
        self._nodes_available = False
        self._hospital_ids: set[str] = set()
        self._hospitals_available = False

    def _rel(self, path: Path) -> str:
        try:
            return path.relative_to(self.data_dir).as_posix()
        except ValueError:
            return path.as_posix()

    def _error(self, location: str, message: str) -> None:
        self._errors.append(f"{location}: {message}")

    def _warning(self, location: str, message: str) -> None:
        self._warnings.append(f"{location}: {message}")

    def validate(self) -> ValidationReport:
        """Validate graph/resources, protocols and scenarios."""
        self._validate_graph()
        self._validate_protocols()
        self._validate_scenarios()
        return ValidationReport(
            errors=self._errors,
            warnings=self._warnings,
            counts=self._counts,
        )

    def _scan_pii(self, text: str, location: str, field_name: str) -> None:
        for description, pattern in PII_PATTERNS:
            if pattern.search(text):
                self._error(
                    location,
                    f"prohibited {description} detected in {field_name}",
                )

    def _read_csv(
        self, path: Path, required_columns: tuple[str, ...]
    ) -> list[tuple[int, dict[str, str]]] | None:
        location = self._rel(path)
        if not path.is_file():
            self._error(location, "missing required file")
            return None
        try:
            with path.open("r", encoding="utf-8-sig", newline="") as handle:
                reader = csv.DictReader(handle)
                if reader.fieldnames is None:
                    self._error(location, "file has no header row")
                    return None
                missing = [
                    column
                    for column in required_columns
                    if column not in reader.fieldnames
                ]
                if missing:
                    self._error(
                        location,
                        f"missing required column(s): {', '.join(missing)}",
                    )
                    return None
                rows: list[tuple[int, dict[str, str]]] = []
                for line_number, raw_row in enumerate(reader, start=2):
                    row = {
                        key: value if value is not None else ""
                        for key, value in raw_row.items()
                        if key is not None
                    }
                    if not any(value.strip() for value in row.values()):
                        continue
                    rows.append((line_number, row))
        except OSError as exc:
            self._error(location, f"could not read file: {exc}")
            return None
        if not rows:
            self._error(location, "no data rows found")
        return rows

    def _required_text(
        self, row: dict[str, str], column: str, location: str
    ) -> str | None:
        value = row.get(column, "").strip()
        if not value:
            self._error(location, f"{column} must not be empty")
            return None
        return value

    def _optional_text(self, row: dict[str, str], column: str) -> str | None:
        value = row.get(column, "").strip()
        return value or None

    def _parse_int(self, row: dict[str, str], column: str, location: str) -> int | None:
        raw = row.get(column, "").strip()
        if not raw:
            self._error(location, f"{column} must be an integer")
            return None
        try:
            return int(raw)
        except ValueError:
            self._error(location, f"{column} must be an integer, got {raw!r}")
            return None

    def _parse_float(
        self, row: dict[str, str], column: str, location: str
    ) -> float | None:
        raw = row.get(column, "").strip()
        if not raw:
            self._error(location, f"{column} must be a number")
            return None
        try:
            value = float(raw)
        except ValueError:
            self._error(location, f"{column} must be a number, got {raw!r}")
            return None
        if not math.isfinite(value):
            self._error(location, f"{column} must be a finite number")
            return None
        return value

    def _parse_optional_float(
        self, row: dict[str, str], column: str, location: str
    ) -> float | None:
        if not row.get(column, "").strip():
            return None
        return self._parse_float(row, column, location)

    def _parse_bool(
        self, row: dict[str, str], column: str, location: str
    ) -> bool | None:
        raw = row.get(column, "").strip().lower()
        if raw in {"1", "true", "yes", "y", "t"}:
            return True
        if raw in {"0", "false", "no", "n", "f"}:
            return False
        self._error(
            location,
            f"{column} must be 0/1 or true/false, got {raw!r}",
        )
        return None

    def _validate_graph(self) -> None:
        self._validate_nodes()
        self._validate_edges()
        self._validate_ambulances()
        self._validate_hospitals()
        self._validate_facilities()

    def _validate_nodes(self) -> None:
        path = self.data_dir / "graph" / "nodes.csv"
        rows = self._read_csv(
            path, ("node_id", "name", "area", "latitude", "longitude")
        )
        if rows is None:
            return
        self._nodes_available = bool(rows)
        self._counts["nodes"] = len(rows)
        seen: set[str] = set()
        for line_number, row in rows:
            location = f"{self._rel(path)}:{line_number}"
            node_id = self._required_text(row, "node_id", location)
            name = self._required_text(row, "name", location)
            _area = self._required_text(row, "area", location)
            latitude = self._parse_float(row, "latitude", location)
            longitude = self._parse_float(row, "longitude", location)
            if node_id is not None:
                if node_id in seen:
                    self._error(location, f"duplicate node_id {node_id!r}")
                else:
                    seen.add(node_id)
                    self._node_ids.add(node_id)
            if name is not None:
                self._scan_pii(name, location, "name")
            if latitude is not None and not -90.0 <= latitude <= 90.0:
                self._error(location, "latitude must be between -90 and 90")
            if longitude is not None and not -180.0 <= longitude <= 180.0:
                self._error(location, "longitude must be between -180 and 180")

    def _validate_edges(self) -> None:
        path = self.data_dir / "graph" / "edges.csv"
        rows = self._read_csv(
            path,
            (
                "source_node_id",
                "target_node_id",
                "distance_km",
                "travel_time_min",
                "bidirectional",
                "street_name",
            ),
        )
        if rows is None:
            return
        self._counts["edges"] = len(rows)
        seen_edges: set[tuple[str, str]] = set()
        adjacency: dict[str, set[str]] = {node_id: set() for node_id in self._node_ids}
        for line_number, row in rows:
            location = f"{self._rel(path)}:{line_number}"
            source = self._required_text(row, "source_node_id", location)
            target = self._required_text(row, "target_node_id", location)
            distance = self._parse_float(row, "distance_km", location)
            travel_time = self._parse_float(row, "travel_time_min", location)
            _bidirectional = self._parse_bool(row, "bidirectional", location)
            street_name = self._optional_text(row, "street_name")
            if street_name is not None:
                self._scan_pii(street_name, location, "street_name")
            valid = True
            if source is not None and target is not None:
                if source == target:
                    self._error(location, "edge must not be a self-loop")
                    valid = False
                if (source, target) in seen_edges:
                    self._error(
                        location,
                        f"duplicate edge {source!r} -> {target!r}",
                    )
                    valid = False
                seen_edges.add((source, target))
                if self._nodes_available:
                    if source not in self._node_ids:
                        self._error(location, f"unknown source_node_id {source!r}")
                        valid = False
                    if target not in self._node_ids:
                        self._error(location, f"unknown target_node_id {target!r}")
                        valid = False
            else:
                valid = False
            if distance is not None and distance <= 0:
                self._error(location, "distance_km must be > 0")
                valid = False
            if travel_time is not None and travel_time <= 0:
                self._error(location, "travel_time_min must be > 0")
                valid = False
            if distance is not None and travel_time is not None:
                implied_speed = distance / (travel_time / 60.0)
                if implied_speed < 1.0 or implied_speed > 120.0:
                    self._error(
                        location,
                        "travel_time_min inconsistent with distance_km "
                        f"(implied speed {implied_speed:.1f} km/h)",
                    )
                    valid = False
            if (
                valid
                and source is not None
                and target is not None
                and source in adjacency
                and target in adjacency
            ):
                adjacency[source].add(target)
                adjacency[target].add(source)

        if self._nodes_available and self._node_ids:
            start = next(iter(self._node_ids))
            visited = {start}
            queue: deque[str] = deque([start])
            while queue:
                current = queue.popleft()
                for neighbor in adjacency.get(current, set()):
                    if neighbor not in visited:
                        visited.add(neighbor)
                        queue.append(neighbor)
            unreachable = sorted(self._node_ids - visited)
            if unreachable:
                display = ", ".join(unreachable[:10])
                suffix = (
                    f" (+{len(unreachable) - 10} more)" if len(unreachable) > 10 else ""
                )
                self._error(
                    self._rel(path),
                    f"graph is not connected; unreachable node(s): {display}{suffix}",
                )

    def _parse_equipment(self, row: dict[str, str], location: str) -> list[str] | None:
        raw = row.get("equipment", "").strip()
        if not raw:
            return []
        if raw.startswith("["):
            try:
                parsed = json.loads(raw)
            except json.JSONDecodeError:
                self._error(location, "equipment is not valid JSON")
                return None
            if not isinstance(parsed, list) or not all(
                isinstance(item, str) and item.strip() for item in parsed
            ):
                self._error(location, "equipment must be a list of non-empty strings")
                return None
            return [item.strip() for item in parsed]
        items = [
            item.strip() for item in raw.replace("|", ";").split(";") if item.strip()
        ]
        return items

    def _validate_ambulances(self) -> None:
        path = self.data_dir / "graph" / "ambulances.csv"
        rows = self._read_csv(
            path,
            (
                "ambulance_id",
                "call_sign",
                "status",
                "node_id",
                "vehicle_type",
                "crew_count",
                "speed_kmph",
                "equipment",
                "fuel_pct",
            ),
        )
        if rows is None:
            return
        self._counts["ambulances"] = len(rows)
        seen_ids: set[str] = set()
        seen_callsigns: set[str] = set()
        observed_statuses: set[str] = set()
        for line_number, row in rows:
            location = f"{self._rel(path)}:{line_number}"
            ambulance_id = self._required_text(row, "ambulance_id", location)
            call_sign = self._required_text(row, "call_sign", location)
            status = self._required_text(row, "status", location)
            node_id = self._required_text(row, "node_id", location)
            vehicle_type = self._required_text(row, "vehicle_type", location)
            crew_count = self._parse_int(row, "crew_count", location)
            speed = self._parse_float(row, "speed_kmph", location)
            _equipment = self._parse_equipment(row, location)
            fuel_pct = self._parse_int(row, "fuel_pct", location)
            if ambulance_id is not None:
                if ambulance_id in seen_ids:
                    self._error(location, f"duplicate ambulance_id {ambulance_id!r}")
                seen_ids.add(ambulance_id)
            if call_sign is not None:
                if call_sign in seen_callsigns:
                    self._error(location, f"duplicate call_sign {call_sign!r}")
                seen_callsigns.add(call_sign)
            if status is not None:
                if status not in AMBULANCE_STATUS_VALUES:
                    self._error(location, f"invalid ambulance status {status!r}")
                else:
                    observed_statuses.add(status)
            if self._nodes_available and node_id is not None:
                if node_id not in self._node_ids:
                    self._error(location, f"unknown node_id {node_id!r}")
            if vehicle_type is not None and vehicle_type not in VEHICLE_TYPE_VALUES:
                self._error(location, f"invalid vehicle_type {vehicle_type!r}")
            if crew_count is not None and crew_count < 0:
                self._error(location, "crew_count must be >= 0")
            if speed is not None and speed <= 0:
                self._error(location, "speed_kmph must be > 0")
            if fuel_pct is not None and not 0 <= fuel_pct <= 100:
                self._error(location, "fuel_pct must be between 0 and 100")
        if rows:
            missing_statuses = sorted(AMBULANCE_STATUS_VALUES - observed_statuses)
            if missing_statuses:
                self._error(
                    self._rel(path),
                    "missing required ambulance status coverage: "
                    + ", ".join(missing_statuses),
                )

    def _validate_hospitals(self) -> None:
        path = self.data_dir / "graph" / "hospitals.csv"
        rows = self._read_csv(
            path,
            (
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
            ),
        )
        if rows is None:
            return
        self._hospitals_available = bool(rows)
        self._counts["hospitals"] = len(rows)
        seen_ids: set[str] = set()
        seen_nodes: set[str] = set()
        for line_number, row in rows:
            location = f"{self._rel(path)}:{line_number}"
            hospital_id = self._required_text(row, "hospital_id", location)
            name = self._required_text(row, "name", location)
            node_id = self._required_text(row, "node_id", location)
            _ed_active = self._parse_bool(row, "ed_active", location)
            capacity = self._parse_int(row, "capacity", location)
            ed_beds_free = self._parse_int(row, "ed_beds_free", location)
            status = self._required_text(row, "status", location)
            latitude = self._parse_optional_float(row, "latitude", location)
            longitude = self._parse_optional_float(row, "longitude", location)
            notes = self._optional_text(row, "notes")
            if hospital_id is not None:
                if hospital_id in seen_ids:
                    self._error(location, f"duplicate hospital_id {hospital_id!r}")
                seen_ids.add(hospital_id)
                self._hospital_ids.add(hospital_id)
            if name is not None:
                self._scan_pii(name, location, "name")
            if node_id is not None:
                if node_id in seen_nodes:
                    self._error(location, f"duplicate hospital node_id {node_id!r}")
                seen_nodes.add(node_id)
                if self._nodes_available and node_id not in self._node_ids:
                    self._error(location, f"unknown node_id {node_id!r}")
            if capacity is not None and capacity < 0:
                self._error(location, "capacity must be >= 0")
            if ed_beds_free is not None:
                if ed_beds_free < 0:
                    self._error(location, "ed_beds_free must be >= 0")
                if capacity is not None and ed_beds_free > capacity:
                    self._error(location, "ed_beds_free must not exceed capacity")
            if status is not None and status not in HOSPITAL_STATUS_VALUES:
                self._error(location, f"invalid hospital status {status!r}")
            if latitude is not None and not -90.0 <= latitude <= 90.0:
                self._error(location, "latitude must be between -90 and 90")
            if longitude is not None and not -180.0 <= longitude <= 180.0:
                self._error(location, "longitude must be between -180 and 180")
            if notes is not None:
                self._scan_pii(notes, location, "notes")

    def _validate_facilities(self) -> None:
        path = self.data_dir / "graph" / "hospital_facilities.csv"
        rows = self._read_csv(path, ("hospital_id", "facility_name", "available"))
        if rows is None:
            return
        self._counts["hospital_facilities"] = len(rows)
        seen: set[tuple[str, str]] = set()
        for line_number, row in rows:
            location = f"{self._rel(path)}:{line_number}"
            hospital_id = self._required_text(row, "hospital_id", location)
            facility_name = self._required_text(row, "facility_name", location)
            _available = self._parse_bool(row, "available", location)
            if hospital_id is not None:
                if self._hospitals_available and hospital_id not in self._hospital_ids:
                    self._error(location, f"unknown hospital_id {hospital_id!r}")
                if facility_name is not None:
                    key = (hospital_id, facility_name)
                    if key in seen:
                        self._error(
                            location,
                            f"duplicate facility {facility_name!r} "
                            f"for hospital {hospital_id!r}",
                        )
                    seen.add(key)

    def _extract_provenance_entries(
        self, payload: Any
    ) -> tuple[list[dict[str, Any]], str | None]:
        if isinstance(payload, list):
            if not all(isinstance(item, dict) for item in payload):
                return [], "every provenance entry must be a JSON object"
            return [dict(item) for item in payload], None
        if isinstance(payload, dict):
            if "doc_id" in payload:
                return [dict(payload)], None
            documents = payload.get("documents")
            if isinstance(documents, list):
                if not all(isinstance(item, dict) for item in documents):
                    return [], "every document entry must be a JSON object"
                return [dict(item) for item in documents], None
            entries: list[dict[str, Any]] = []
            for key, value in payload.items():
                if not isinstance(value, dict):
                    return (
                        [],
                        f"entry '{key}' must be a JSON object or use a documents list",
                    )
                entry = dict(value)
                entry.setdefault("doc_id", key)
                entries.append(entry)
            return entries, None
        return [], "expected a JSON list, object, or documents object"

    def _validate_protocols(self) -> None:
        protocols_dir = self.data_dir / "protocols"
        provenance_path = protocols_dir / "provenance.json"
        provenance_rel = self._rel(provenance_path)
        if not provenance_path.is_file():
            self._error(provenance_rel, "missing required file")
            return
        try:
            payload: Any = json.loads(provenance_path.read_text(encoding="utf-8"))
        except OSError as exc:
            self._error(provenance_rel, f"could not read file: {exc}")
            return
        except json.JSONDecodeError as exc:
            self._error(provenance_rel, f"invalid JSON: {exc.msg}")
            return

        entries, shape_error = self._extract_provenance_entries(payload)
        if shape_error is not None:
            self._error(provenance_rel, shape_error)
            return
        self._counts["protocol_documents"] = len(entries)
        if not entries:
            self._error(provenance_rel, "no protocol documents found")

        markdown_files = {
            path.name: path
            for path in protocols_dir.glob("*.md")
            if path.name.lower() != "readme.md"
        }
        markdown_paths = {path.resolve() for path in markdown_files.values()}
        if not markdown_files:
            self._error(
                self._rel(protocols_dir), "no protocol Markdown documents found"
            )

        seen_doc_ids: set[str] = set()
        matched_paths: set[Path] = set()
        approved_count = 0
        for index, entry in enumerate(entries, start=1):
            location = f"{provenance_rel} entry {index}"
            required_fields = (
                "doc_id",
                "title",
                "source_name",
                "license_or_permission",
                "approval_status",
                "checksum",
            )
            fields: dict[str, str] = {}
            for field_name in required_fields:
                raw_value = entry.get(field_name)
                if not isinstance(raw_value, str) or not raw_value.strip():
                    self._error(
                        location,
                        f"{field_name} must be a non-empty string",
                    )
                else:
                    fields[field_name] = raw_value.strip()
            doc_id = fields.get("doc_id")
            title = fields.get("title")
            source_name = fields.get("source_name")
            approval_status = fields.get("approval_status")
            checksum = fields.get("checksum")
            if doc_id is not None:
                if doc_id in seen_doc_ids:
                    self._error(location, f"duplicate doc_id {doc_id!r}")
                seen_doc_ids.add(doc_id)
            for field_name, value in (("title", title), ("source_name", source_name)):
                if value is not None:
                    self._scan_pii(value, location, field_name)
            if approval_status is not None:
                if approval_status not in APPROVAL_STATUSES:
                    self._error(
                        location,
                        f"invalid approval_status {approval_status!r}",
                    )
                elif approval_status == "approved":
                    approved_count += 1
            source_url = entry.get("source_url")
            if source_url is not None:
                if not isinstance(source_url, str) or not source_url.strip():
                    self._error(location, "source_url must be a URL string or null")
                else:
                    parsed_url = urlparse(source_url.strip())
                    if (
                        parsed_url.scheme not in {"http", "https"}
                        or not parsed_url.netloc
                        or any(ch.isspace() for ch in source_url.strip())
                    ):
                        self._error(location, "source_url must be a valid http(s) URL")
            notes = entry.get("notes")
            if notes is not None:
                if not isinstance(notes, str):
                    self._error(location, "notes must be a string or null")
                else:
                    self._scan_pii(notes, location, "notes")

            candidate: Path | None = None
            file_ref = entry.get("file", entry.get("filename"))
            if file_ref is not None:
                if not isinstance(file_ref, str) or not file_ref.strip():
                    self._error(location, "file must be a non-empty string")
                else:
                    protocols_root = protocols_dir.resolve()
                    resolved = (protocols_dir / file_ref.strip()).resolve()
                    try:
                        resolved.relative_to(protocols_root)
                    except ValueError:
                        self._error(location, "file path escapes protocols directory")
                    else:
                        candidate = resolved
            elif doc_id is not None:
                candidate = (protocols_dir / f"{doc_id}.md").resolve()
            if candidate is None:
                continue
            if not candidate.is_file():
                self._error(
                    location,
                    f"no matching Markdown document for doc_id {doc_id!r}",
                )
                continue
            matched_paths.add(candidate)
            try:
                content = candidate.read_text(encoding="utf-8")
            except OSError as exc:
                self._error(
                    self._rel(candidate),
                    f"could not read protocol document: {exc}",
                )
                continue
            if not content.strip():
                self._error(self._rel(candidate), "protocol document is empty")
            self._scan_pii(content, self._rel(candidate), "document text")
            if checksum is not None:
                normalized = checksum.strip()
                if normalized.lower().startswith("sha256:"):
                    normalized = normalized[7:]
                normalized = normalized.lower()
                if _SHA256_MARKER.fullmatch(checksum.strip()):
                    actual = hashlib.sha256(candidate.read_bytes()).hexdigest()
                    if actual != normalized:
                        self._error(
                            location, "checksum does not match document content"
                        )
                else:
                    self._warning(
                        location,
                        "checksum is not a 64-character SHA-256 digest; "
                        "content hash not verified",
                    )

        for path in sorted(markdown_paths - matched_paths):
            self._error(
                self._rel(path),
                "protocol document has no provenance entry",
            )
        if entries and approved_count == 0:
            self._warning(provenance_rel, "no protocol documents marked approved")

    def _scenario_field_text(
        self, record: dict[str, Any], key: str, location: str
    ) -> str | None:
        value = record.get(key)
        if not isinstance(value, str) or not value.strip():
            self._error(location, f"{key} must be a non-empty string")
            return None
        return value.strip()

    def _validate_scenarios(self) -> None:
        text_dir = self.data_dir / "scenarios" / "text"
        if not text_dir.is_dir():
            self._error(self._rel(text_dir), "missing required directory")
            return
        files = sorted(text_dir.glob("*.jsonl"))
        if not files:
            self._error(self._rel(text_dir), "no scenario JSONL files found")
            return
        splits_path = self.data_dir / "scenarios" / "splits.json"
        if not splits_path.is_file():
            self._warning(
                self._rel(splits_path),
                "split freeze file not found (recommended)",
            )

        seen_ids: dict[str, str] = {}
        families: dict[str, set[str]] = {}
        seen_texts: dict[str, tuple[str, str]] = {}
        scenario_count = 0
        for path in files:
            file_rel = self._rel(path)
            try:
                with path.open("r", encoding="utf-8") as handle:
                    for line_number, raw_line in enumerate(handle, start=1):
                        line = raw_line.strip()
                        if not line:
                            continue
                        location = f"{file_rel}:{line_number}"
                        try:
                            record: Any = json.loads(line)
                        except json.JSONDecodeError as exc:
                            self._error(location, f"invalid JSON: {exc.msg}")
                            continue
                        if not isinstance(record, dict):
                            self._error(location, "scenario line must be a JSON object")
                            continue
                        scenario_count += 1
                        self._validate_scenario_record(
                            record,
                            location,
                            seen_ids,
                            families,
                            seen_texts,
                        )
            except OSError as exc:
                self._error(file_rel, f"could not read file: {exc}")
                continue

        for family, splits_used in sorted(families.items()):
            if len(splits_used) > 1:
                self._error(
                    "scenarios",
                    f"template_family {family!r} appears across splits: "
                    + ", ".join(sorted(splits_used)),
                )
        if scenario_count == 0:
            self._error(self._rel(text_dir), "no scenario records found")
        self._counts["scenarios"] = scenario_count

    def _validate_scenario_record(
        self,
        record: dict[str, Any],
        location: str,
        seen_ids: dict[str, str],
        families: dict[str, set[str]],
        seen_texts: dict[str, tuple[str, str]],
    ) -> None:
        required = (
            "scenario_id",
            "template_family",
            "split",
            "category",
            "language_variant",
            "text",
            "gold",
            "synthetic",
        )
        missing = [key for key in required if key not in record]
        if missing:
            self._error(
                location,
                f"missing required key(s): {', '.join(missing)}",
            )
            return
        if record.get("synthetic") is not True:
            self._error(location, "synthetic must be true")

        scenario_id = self._scenario_field_text(record, "scenario_id", location)
        template_family = self._scenario_field_text(record, "template_family", location)
        split = self._scenario_field_text(record, "split", location)
        category = self._scenario_field_text(record, "category", location)
        _language_variant = self._scenario_field_text(
            record, "language_variant", location
        )
        text = self._scenario_field_text(record, "text", location)

        if split is not None and split not in SCENARIO_SPLITS:
            self._error(location, f"invalid split {split!r}")
        if category is not None and category not in SCENARIO_CATEGORIES:
            self._error(location, f"invalid category {category!r}")
        if scenario_id is not None:
            previous = seen_ids.get(scenario_id)
            if previous is not None:
                self._error(
                    location,
                    f"duplicate scenario_id {scenario_id!r} (first seen at {previous})",
                )
            else:
                seen_ids[scenario_id] = location
        if template_family is not None and split in SCENARIO_SPLITS:
            families.setdefault(template_family, set()).add(split)
        if text is not None:
            self._scan_pii(text, location, "text")
            previous_text = seen_texts.get(text)
            if previous_text is not None:
                previous_id, previous_split = previous_text
                if previous_split == split:
                    self._error(
                        location,
                        "duplicate text within split "
                        f"(first seen in scenario {previous_id!r})",
                    )
                else:
                    self._error(
                        location,
                        "duplicate text across splits "
                        f"(first seen in scenario {previous_id!r} "
                        f"in split {previous_split!r})",
                    )
            else:
                seen_texts[text] = (
                    scenario_id or "<unknown>",
                    split or "<unknown>",
                )
        notes = record.get("notes")
        if notes is not None and not isinstance(notes, str):
            self._error(location, "notes must be a string or null")

        gold = record.get("gold")
        if not isinstance(gold, dict):
            self._error(location, "gold must be a JSON object")
            return
        self._validate_gold(gold, location)

    def _validate_gold(self, gold: dict[str, Any], location: str) -> None:
        required = (
            "location_text",
            "location_node_id",
            "reported_symptoms",
            "age_years",
            "consciousness",
            "breathing",
            "missing_fields",
        )
        missing = [key for key in required if key not in gold]
        if missing:
            self._error(
                location,
                f"gold missing required key(s): {', '.join(missing)}",
            )
            return

        gold_valid = True
        location_text = gold.get("location_text")
        if location_text is not None:
            if not isinstance(location_text, str) or not location_text.strip():
                self._error(location, "gold.location_text must be a string or null")
                gold_valid = False
                location_text = None
            else:
                self._scan_pii(location_text, location, "gold.location_text")
                location_text = location_text.strip()

        node_id = gold.get("location_node_id")
        if node_id is not None:
            if not isinstance(node_id, str) or not node_id.strip():
                self._error(
                    location,
                    "gold.location_node_id must be a string or null",
                )
                gold_valid = False
                node_id = None
            else:
                node_id = node_id.strip()
                if self._nodes_available and node_id not in self._node_ids:
                    self._error(
                        location,
                        f"gold.location_node_id {node_id!r} not found in nodes",
                    )
                    gold_valid = False

        symptoms = gold.get("reported_symptoms")
        if not isinstance(symptoms, list) or not all(
            isinstance(item, str) and item.strip() for item in symptoms
        ):
            self._error(
                location,
                "gold.reported_symptoms must be a list of non-empty strings",
            )
            gold_valid = False
            symptoms = []

        age_years = gold.get("age_years")
        if age_years is not None:
            if (
                isinstance(age_years, bool)
                or not isinstance(age_years, int)
                or not 0 <= age_years <= 120
            ):
                self._error(
                    location,
                    "gold.age_years must be an integer between 0 and 120 or null",
                )
                gold_valid = False

        consciousness = gold.get("consciousness")
        if (
            not isinstance(consciousness, str)
            or consciousness not in CONSCIOUSNESS_VALUES
        ):
            self._error(location, "gold.consciousness has an invalid value")
            gold_valid = False

        breathing = gold.get("breathing")
        if not isinstance(breathing, str) or breathing not in BREATHING_VALUES:
            self._error(location, "gold.breathing has an invalid value")
            gold_valid = False

        missing_fields = gold.get("missing_fields")
        if not isinstance(missing_fields, list) or not all(
            isinstance(item, str) and item in MISSING_FIELD_KEYS
            for item in missing_fields
        ):
            self._error(
                location,
                "gold.missing_fields must be a list of allowed field names",
            )
            return
        if len(missing_fields) != len(set(missing_fields)):
            self._error(location, "gold.missing_fields must not contain duplicates")
            gold_valid = False
        if not gold_valid:
            return

        expected: list[str] = []
        if location_text is None and node_id is None:
            expected.append("location")
        if not symptoms:
            expected.append("reported_symptoms")
        if age_years is None:
            expected.append("age_years")
        if consciousness == "unknown":
            expected.append("consciousness")
        if breathing == "unknown":
            expected.append("breathing")
        if set(missing_fields) != set(expected):
            self._error(
                location,
                f"gold.missing_fields mismatch: expected {expected}, "
                f"got {missing_fields}",
            )


def validate_dataset(data_dir: Path) -> ValidationReport:
    """Validate one synthetic dataset directory and return the report."""
    return DatasetValidator(data_dir).validate()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Validate synthetic triage datasets before seeding/evaluation."
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=Path("data"),
        help="Dataset root containing graph/, scenarios/ and protocols/",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report = validate_dataset(args.data_dir)
    for warning in report.warnings:
        print(f"warning: {warning}", file=sys.stderr)
    if report.errors:
        for error in report.errors:
            print(f"error: {error}", file=sys.stderr)
        print(
            f"Validation failed: {len(report.errors)} error(s), "
            f"{len(report.warnings)} warning(s).",
            file=sys.stderr,
        )
        return 1
    print("Data validation passed.")
    for name, count in report.counts.items():
        print(f"  {name}: {count}")
    if report.warnings:
        print(f"Warnings: {len(report.warnings)}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
