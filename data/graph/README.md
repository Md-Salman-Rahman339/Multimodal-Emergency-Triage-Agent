# Synthetic Road Graph and Simulated Resources (`data/graph/`)

All files in this directory are **synthetic academic simulation fixtures** inspired
by Dhaka/Mirpur area names and approximate synthetic coordinates. They are **not**
real road networks, real traffic times, real ambulances, or real hospital capacities.

## Files

- `nodes.csv` — 36 synthetic road nodes (`node_id, name, area, latitude, longitude`).
- `edges.csv` — 68 synthetic road edges (`source_node_id, target_node_id, distance_km, travel_time_min, bidirectional, street_name`). All edge distances strictly exceed straight-line Haversine distances and imply urban speeds of 20–40 km/h, ensuring straight-line Haversine heuristics divided by `>= 40 km/h` are admissible and consistent for A*. One edge (`west_access_clinic -> gabtoli`) is documented as one-way outbound (`bidirectional=0`) so `hosp-005` exercises the unreachable-hospital exclusion rule while the undirected graph remains connected.
- `ambulances.csv` — 8 simulated ambulances covering all four `AmbulanceStatus` values (`available`, `busy`, `offline`, `maintenance`) plus an available zero-crew unit (`amb-005`).
- `hospitals.csv` — 5 simulated hospitals covering all three `HospitalStatus` values (`open`, `diversion`, `closed`) and every documented exclusion case (ED inactive, zero free beds, missing required facility, and unreachable).
- `hospital_facilities.csv` — simulated facility matrix (`er_basic`, `cardiac_care`, `trauma`, `pediatric`, `ventilator`, `imaging`, `burn_unit`) for all 5 hospitals.
- `location_aliases.json` — Bangla, Banglish, and English text aliases mapped to `node_id` values for scenario generation and extraction.

## Seeding and Validation

Validate and seed into a local SQLite database (never commit `.sqlite3` files):

```powershell
$env:PYTHONPATH = "src"
python scripts/validate_data.py --data-dir data
python scripts/seed_db.py --data-dir data
```

Note: `validate_data.py` checks scenarios (`data/scenarios/text/*.jsonl`) as well as
graph and protocol fixtures; scenario fixtures are delivered in T2.
