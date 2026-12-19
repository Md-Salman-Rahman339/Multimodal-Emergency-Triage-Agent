"""Deterministic simulation helpers for the visual MVP.

No real AI, no real medical logic, and no network calls live here. These
functions only create clearly-labelled simulated records for the academic
prototype.
"""

from __future__ import annotations

import math
import re
from datetime import datetime

import pandas as pd

EXAMPLE_EMERGENCY_TEXT = (
    "আমার বাবা হঠাৎ বুকে ব্যথা নিয়ে পড়ে গেছেন। আমরা মিরপুর ১০ নম্বরে আছি।"
)

NEW_CASE_STATUS = "Awaiting Human Review"

AUDIO_SIMULATION_MESSAGE = (
    "Audio uploaded successfully. Transcription is currently simulated. "
    "Whisper integration is not implemented."
)


def make_case_id(sequence: int) -> str:
    """Return a deterministic simulated case id, e.g. SIM-001."""
    return f"SIM-{sequence:03d}"


def validate_emergency_text(text: str) -> str | None:
    """Return an error message if the text is not acceptable, else None."""
    cleaned = (text or "").strip()
    if not cleaned:
        return "Please enter an emergency description before processing."
    if len(cleaned) < 3:
        return "The emergency description is too short. Please add more detail."
    return None


def create_simulated_case(
    text: str,
    sequence: int,
    source: str = "text",
    audio_filename: str | None = None,
    created_at: str | None = None,
) -> dict[str, str]:
    """Create a simulated emergency case dictionary.

    Fields we do not know yet are stored as "Unknown" (never invented).
    The record lives only in Streamlit session state; it is not written to the
    CSV datasets.
    """
    timestamp = created_at or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return {
        "case_id": make_case_id(sequence),
        "reported_description": (text or "").strip(),
        "location": "Unknown",
        "category": "Unknown",
        "status": NEW_CASE_STATUS,
        "created_at": timestamp,
        "assigned_ambulance": "",
        "recommended_hospital": "",
        "source": source,
        "audio_filename": audio_filename or "",
    }


# ---------------------------------------------------------------------------
# Simulated patient-information extraction (deterministic keyword matching)
# ---------------------------------------------------------------------------

UNKNOWN = "Unknown"

FIELD_LABELS: dict[str, str] = {
    "location": "Location",
    "symptoms": "Reported symptoms",
    "age": "Age",
    "consciousness": "Consciousness",
    "breathing": "Breathing status",
}

REVIEW_PENDING = "Pending Human Review"
REVIEW_EDITED = "Edits Saved"
REVIEW_DONE = "Reviewed by Operator"

_BANGLA_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")

# Ordered specific-first so "মিরপুর 10" wins over the generic "মিরপুর".
_LOCATION_KEYWORDS: list[tuple[str, str]] = [
    ("মিরপুর 10", "Mirpur 10"),
    ("mirpur 10", "Mirpur 10"),
    ("মিরপুর", "Mirpur"),
    ("mirpur", "Mirpur"),
    ("ধানমন্ডি", "Dhanmondi"),
    ("ধানমণ্ডি", "Dhanmondi"),
    ("dhanmondi", "Dhanmondi"),
    ("গুলশান", "Gulshan"),
    ("গুলশন", "Gulshan"),
    ("gulshan", "Gulshan"),
    ("উত্তরা", "Uttara"),
    ("uttara", "Uttara"),
    ("মতিঝিল", "Motijheel"),
    ("motijheel", "Motijheel"),
    ("বনানী", "Banani"),
    ("banani", "Banani"),
    ("মোহাম্মদপুর", "Mohammadpur"),
    ("mohammadpur", "Mohammadpur"),
    ("লালবাগ", "Lalbagh"),
    ("lalbagh", "Lalbagh"),
    ("বসুন্ধরা", "Bashundhara"),
    ("bashundhara", "Bashundhara"),
    ("খিলগাঁও", "Khilgaon"),
    ("খিলগাও", "Khilgaon"),
    ("khilgaon", "Khilgaon"),
    ("যাত্রাবাড়ী", "Jatrabari"),
    ("যাত্রাবাড়ী", "Jatrabari"),
    ("jatrabari", "Jatrabari"),
    ("তেজগাঁও", "Tejgaon"),
    ("তেজগাও", "Tejgaon"),
    ("tejgaon", "Tejgaon"),
]

_SYMPTOM_KEYWORDS: list[tuple[tuple[str, ...], str]] = [
    (("বুকে ব্যথা", "বুক ব্যথা", "chest pain"), "Chest pain"),
    (
        (
            "শ্বাসকষ্ট",
            "শ্বাস কষ্ট",
            "shortness of breath",
            "difficulty breathing",
            "breathing difficulty",
            "can't breathe",
            "cannot breathe",
        ),
        "Difficulty breathing",
    ),
    (("অজ্ঞান", "অচেতন", "unconscious", "unresponsive"), "Unconscious"),
    (("জ্বর", "fever"), "Fever"),
    (("মাথা ঘোরা", "মাথা ঘুরছে", "dizzy", "dizziness"), "Dizziness"),
    (("পড়ে গেছেন", "পড়ে", "fell", "fall", "collapsed", "collapse"), "Fall / collapse"),
    (("আহত", "injur", "wound", "bleeding", "রক্ত"), "Injury / bleeding"),
    (("পুড়ে", "burn", "আগুন"), "Burn"),
    (("প্রসব", "labor", "labour"), "Labor"),
    (("খিঁচুনি", "seizure", "convulsion"), "Seizure"),
    (("বমি", "vomit"), "Vomiting"),
    (("স্ট্রোক", "stroke"), "Stroke-like symptoms (reported)"),
]

_UNCONSCIOUS_KEYWORDS = (
    "অজ্ঞান",
    "অচেতন",
    "unconscious",
    "not conscious",
    "unresponsive",
    "not responding",
)
_CONSCIOUS_KEYWORDS = ("সচেতন", "জ্ঞান আছে", "conscious", "alert", "awake")

_NOT_BREATHING_KEYWORDS = (
    "শ্বাস নিচ্ছে না",
    "শ্বাস বন্ধ",
    "not breathing",
    "no breathing",
    "stopped breathing",
)
_DIFFICULT_BREATHING_KEYWORDS = (
    "শ্বাসকষ্ট",
    "শ্বাস কষ্ট",
    "শ্বাসতে কষ্ট",
    "shortness of breath",
    "difficulty breathing",
    "breathing difficulty",
    "can't breathe",
    "cannot breathe",
)
_NORMAL_BREATHING_KEYWORDS = (
    "স্বাভাবিক শ্বাস",
    "breathing normally",
    "normal breathing",
    "breathing is normal",
)

_AGE_PATTERNS = (
    re.compile(r"(\d{1,3})\s*(?:বছর|years?\s*old|years?|yrs?)"),
    re.compile(r"(?:age|বয়স)\s*(?:is|:|-)?\s*(\d{1,3})"),
)


def _normalize(text: str) -> str:
    """Convert Bangla digits to ASCII and trim whitespace."""
    return (text or "").translate(_BANGLA_DIGITS).strip()


def _is_missing_value(value: str | None) -> bool:
    if value is None:
        return True
    cleaned = str(value).strip()
    return cleaned == "" or cleaned.lower() == "unknown"


def clean_field_value(value: str | None) -> str:
    """Normalise an operator-entered field, turning blanks into 'Unknown'."""
    cleaned = (value or "").strip()
    if not cleaned or cleaned.lower() == "unknown":
        return UNKNOWN
    return cleaned


def _extract_location(lowered: str) -> str:
    for keyword, canonical in _LOCATION_KEYWORDS:
        if keyword in lowered:
            return canonical
    return UNKNOWN


def _extract_symptoms(lowered: str) -> str:
    found: list[str] = []
    for keywords, label in _SYMPTOM_KEYWORDS:
        if any(keyword in lowered for keyword in keywords) and label not in found:
            found.append(label)
    return "; ".join(found) if found else UNKNOWN


def _extract_age(normalized_text: str) -> str:
    lowered = normalized_text.lower()
    for pattern in _AGE_PATTERNS:
        match = pattern.search(lowered)
        if match:
            age = int(match.group(1))
            if 0 <= age <= 120:
                return str(age)
    return UNKNOWN


def _extract_consciousness(lowered: str) -> str:
    if any(keyword in lowered for keyword in _UNCONSCIOUS_KEYWORDS):
        return "Unconscious"
    if any(keyword in lowered for keyword in _CONSCIOUS_KEYWORDS):
        return "Conscious"
    return UNKNOWN


def _extract_breathing(lowered: str) -> str:
    if any(keyword in lowered for keyword in _NOT_BREATHING_KEYWORDS):
        return "Not breathing"
    if any(keyword in lowered for keyword in _DIFFICULT_BREATHING_KEYWORDS):
        return "Difficulty breathing"
    if any(keyword in lowered for keyword in _NORMAL_BREATHING_KEYWORDS):
        return "Normal"
    return UNKNOWN


def extract_patient_info(reported_text: str) -> dict[str, str]:
    """Deterministically extract structured fields from a reported description.

    Only values supported by the text are returned; everything else is
    "Unknown". This is simulated keyword matching, not a medical assessment.
    """
    normalized = _normalize(reported_text)
    lowered = normalized.lower()
    return {
        "location": _extract_location(lowered),
        "symptoms": _extract_symptoms(lowered),
        "age": _extract_age(normalized),
        "consciousness": _extract_consciousness(lowered),
        "breathing": _extract_breathing(lowered),
    }


def get_missing_fields(fields: dict[str, str]) -> list[str]:
    """Return display labels for fields that are empty or 'Unknown'."""
    return [
        label
        for key, label in FIELD_LABELS.items()
        if _is_missing_value(fields.get(key))
    ]


def illustrative_confidence(fields: dict[str, str]) -> int:
    """Return an illustrative 0-100 score = share of fields that were found.

    This is NOT a model probability or validated confidence; it only reflects
    how many fields were matched.
    """
    total = len(FIELD_LABELS)
    present = sum(
        1 for key in FIELD_LABELS if not _is_missing_value(fields.get(key))
    )
    return round(100 * present / total) if total else 0


# ---------------------------------------------------------------------------
# Simulated routing / ETA helpers (no real routing algorithm yet)
# ---------------------------------------------------------------------------

# Illustrative constants used only for the academic simulation.
ILLUSTRATIVE_SPEED_KMH = 30.0
ILLUSTRATIVE_ROAD_FACTOR = 1.35

DEFAULT_EMERGENCY_LOCATION = "Mirpur 10"

# Fictional/synthetic coordinates for the Dhaka-area locations used in the data.
_LOCATION_COORDS: dict[str, tuple[float, float]] = {
    "Mirpur 10": (23.8103, 90.3735),
    "Mirpur": (23.8069, 90.3687),
    "Dhanmondi": (23.7465, 90.3760),
    "Gulshan": (23.7925, 90.4078),
    "Uttara": (23.8759, 90.3795),
    "Motijheel": (23.7332, 90.4177),
    "Banani": (23.7944, 90.4045),
    "Mohammadpur": (23.7667, 90.3623),
    "Lalbagh": (23.7181, 90.3880),
    "Bashundhara": (23.8103, 90.4125),
    "Khilgaon": (23.7474, 90.4252),
    "Jatrabari": (23.7128, 90.4360),
    "Tejgaon": (23.7630, 90.4070),
}
_LOCATION_LOOKUP = {
    name.strip().lower(): coords for name, coords in _LOCATION_COORDS.items()
}


def location_to_coordinates(location_name: str | None) -> tuple[float, float] | None:
    """Return (latitude, longitude) for a known location name, else None."""
    if not location_name:
        return None
    return _LOCATION_LOOKUP.get(str(location_name).strip().lower())


def resolve_emergency_location(
    submitted_cases: list[dict] | None,
    extraction_records: dict | None,
    cases_df: pd.DataFrame | None = None,
) -> dict[str, object]:
    """Pick the simulated emergency location.

    Priority:
      1. Newest session-submitted case whose extracted/edited location is known.
      2. Newest CSV case whose location is known.
      3. Default simulation location (Mirpur 10).
    """
    for case in reversed(list(submitted_cases or [])):
        case_id = case.get("case_id", "")
        record = (extraction_records or {}).get(case_id, {})
        candidates = [
            (record.get("fields") or {}).get("location"),
            case.get("location"),
        ]
        for location in candidates:
            coords = location_to_coordinates(location)
            if coords:
                return {
                    "location": location,
                    "latitude": coords[0],
                    "longitude": coords[1],
                    "source": f"session case {case_id}",
                }

    if cases_df is not None and not cases_df.empty:
        df = cases_df.copy()
        df["_created"] = pd.to_datetime(df["created_at"], errors="coerce")
        df = df.sort_values("_created", ascending=False, na_position="last")
        for _, row in df.iterrows():
            location = row.get("location")
            coords = location_to_coordinates(location)
            if coords:
                return {
                    "location": location,
                    "latitude": coords[0],
                    "longitude": coords[1],
                    "source": f"CSV case {row.get('case_id')}",
                }

    default_coords = location_to_coordinates(DEFAULT_EMERGENCY_LOCATION)
    return {
        "location": DEFAULT_EMERGENCY_LOCATION,
        "latitude": default_coords[0],
        "longitude": default_coords[1],
        "source": "default simulation location",
    }


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance between two points in kilometres."""
    radius_km = 6371.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = (
        math.sin(dphi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    )
    return 2 * radius_km * math.asin(math.sqrt(a))


def prepare_ambulance_options(
    ambulances_df: pd.DataFrame,
    emergency_lat: float,
    emergency_lon: float,
) -> pd.DataFrame:
    """Add deterministic illustrative availability, distance, cost, and ETA."""
    df = ambulances_df.copy()
    if df.empty:
        for column in ("available", "distance_km", "route_cost_km", "eta_minutes"):
            df[column] = pd.Series(dtype="float")
        return df

    normalized = df["status"].astype(str).str.strip().str.lower()
    df["available"] = normalized.eq("available")

    distances = [
        haversine_km(float(lat), float(lon), emergency_lat, emergency_lon)
        for lat, lon in zip(df["latitude"], df["longitude"])
    ]
    df["distance_km"] = [round(d, 1) for d in distances]
    df["route_cost_km"] = [
        round(d * ILLUSTRATIVE_ROAD_FACTOR, 1) for d in distances
    ]
    df["eta_minutes"] = [
        round((d * ILLUSTRATIVE_ROAD_FACTOR) / ILLUSTRATIVE_SPEED_KMH * 60, 1)
        for d in distances
    ]
    return df


def select_ambulance(options_df: pd.DataFrame) -> dict | None:
    """Select the available ambulance with the lowest illustrative ETA.

    Excludes unavailable ambulances entirely. Tie-break: ambulance_id.
    Returns None when no ambulance is available.
    """
    if options_df.empty:
        return None
    available = options_df[options_df["available"]]
    if available.empty:
        return None
    ranked = available.sort_values(["eta_minutes", "ambulance_id"])
    return ranked.iloc[0].to_dict()


def simulate_route(
    start: tuple[float, float],
    end: tuple[float, float],
    steps: int = 16,
    bend: float = 0.12,
) -> list[tuple[float, float]]:
    """Return a deterministic curved list of (lat, lon) points between two places.

    This is a simple quadratic curve for visualisation only. It is NOT a road
    route and does not use any routing algorithm.
    """
    start_lat, start_lon = float(start[0]), float(start[1])
    end_lat, end_lon = float(end[0]), float(end[1])
    dlat = end_lat - start_lat
    dlon = end_lon - start_lon
    mid_lat = (start_lat + end_lat) / 2
    mid_lon = (start_lon + end_lon) / 2
    control_lat = mid_lat + bend * dlon
    control_lon = mid_lon - bend * dlat

    points: list[tuple[float, float]] = []
    for i in range(steps + 1):
        t = i / steps
        lat = (
            (1 - t) ** 2 * start_lat
            + 2 * (1 - t) * t * control_lat
            + t**2 * end_lat
        )
        lon = (
            (1 - t) ** 2 * start_lon
            + 2 * (1 - t) * t * control_lon
            + t**2 * end_lon
        )
        points.append((round(lat, 6), round(lon, 6)))
    return points


# ---------------------------------------------------------------------------
# Simulated hospital filtering and ranking (deterministic, no real dispatch)
# ---------------------------------------------------------------------------

DEFAULT_REQUIRED_FACILITIES: tuple[str, ...] = ("Emergency",)


def parse_facilities(facilities_text: str) -> list[str]:
    """Split a semicolon-separated facilities string into a clean list."""
    return [
        part.strip()
        for part in str(facilities_text or "").split(";")
        if part.strip()
    ]


def all_facility_options(hospitals_df: pd.DataFrame) -> list[str]:
    """Return the sorted unique facility names present in the dataset."""
    names: set[str] = set()
    if "facilities" not in hospitals_df.columns:
        return []
    for value in hospitals_df["facilities"]:
        names.update(parse_facilities(value))
    return sorted(names)


def prepare_hospital_options(
    hospitals_df: pd.DataFrame,
    emergency_lat: float,
    emergency_lon: float,
    required_facilities: list[str],
) -> pd.DataFrame:
    """Add deterministic eligibility checks, travel time, and explanations."""
    df = hospitals_df.copy()
    if df.empty:
        for column in (
            "ed_open",
            "capacity_ok",
            "facilities_ok",
            "eligible",
            "travel_km",
            "eta_minutes",
            "eligibility",
            "explanation",
        ):
            df[column] = pd.Series(dtype="object")
        return df

    required = [str(item).strip() for item in required_facilities if str(item).strip()]
    df["facility_list"] = df["facilities"].apply(parse_facilities)
    df["ed_open"] = (
        df["emergency_department_status"]
        .astype(str)
        .str.strip()
        .str.lower()
        .eq("open")
    )
    df["_capacity_num"] = (
        pd.to_numeric(df["available_capacity"], errors="coerce").fillna(0).astype(int)
    )
    df["capacity_ok"] = df["_capacity_num"] > 0

    def _has_required(facility_list: list[str]) -> bool:
        have = {item.lower() for item in facility_list}
        return all(req.lower() in have for req in required)

    df["facilities_ok"] = df["facility_list"].apply(_has_required)
    df["eligible"] = df["ed_open"] & df["capacity_ok"] & df["facilities_ok"]

    distances = [
        haversine_km(float(lat), float(lon), emergency_lat, emergency_lon)
        for lat, lon in zip(df["latitude"], df["longitude"])
    ]
    df["travel_km"] = [
        round(d * ILLUSTRATIVE_ROAD_FACTOR, 1) for d in distances
    ]
    df["eta_minutes"] = [
        round((d * ILLUSTRATIVE_ROAD_FACTOR) / ILLUSTRATIVE_SPEED_KMH * 60, 1)
        for d in distances
    ]

    eligibility: list[str] = []
    explanations: list[str] = []
    for _, row in df.iterrows():
        ed_ok = bool(row["ed_open"])
        cap_ok = bool(row["capacity_ok"])
        fac_ok = bool(row["facilities_ok"])
        capacity = int(row["_capacity_num"])
        missing = [
            req
            for req in required
            if req.lower() not in {f.lower() for f in row["facility_list"]}
        ]
        if ed_ok and cap_ok and fac_ok:
            eligibility.append("Eligible")
            explanations.append(
                f"Eligible: ED is Open, {capacity} bed(s) available, "
                "required facilities present."
            )
        else:
            reasons: list[str] = []
            if not ed_ok:
                reasons.append(
                    f"ED status is {row['emergency_department_status']} (not Open)"
                )
            if not cap_ok:
                reasons.append(f"available capacity is {capacity} (must be > 0)")
            if not fac_ok:
                reasons.append("missing required facilities: " + ", ".join(missing))
            eligibility.append("Ineligible")
            explanations.append("Excluded: " + "; ".join(reasons))

    df["eligibility"] = eligibility
    df["explanation"] = explanations
    return df.drop(columns=["_capacity_num"])


def rank_eligible_hospitals(prepared_df: pd.DataFrame) -> pd.DataFrame:
    """Return only eligible hospitals, ranked by illustrative travel time.

    Tie-break: hospital_id (ascending).
    """
    if prepared_df.empty:
        return prepared_df
    eligible = prepared_df[prepared_df["eligible"]].copy()
    if eligible.empty:
        return eligible
    return eligible.sort_values(["eta_minutes", "hospital_id"]).reset_index(drop=True)
