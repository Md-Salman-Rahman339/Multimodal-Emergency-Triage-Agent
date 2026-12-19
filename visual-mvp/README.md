# Multimodal Emergency Triage Agent — Visual MVP

> **Academic simulation only. Not a real medical triage or emergency dispatch
> system. All recommendations require human review. All data is synthetic.**

**Live app (deployed on Streamlit Community Cloud):**
<https://md-salman-rahman339-multimodal-emergency--visual-mvpapp-457ttz.streamlit.app/>

## 1. Project Introduction

This is **Stage 1** of the **Multimodal Emergency Triage Agent**, a university
academic project. It is a lightweight, interactive **Streamlit** visual MVP that
demonstrates how a simulated emergency-response workflow could operate end to end:

1. Emergency input (Bangla text and optional audio upload).
2. Simulated audio-processing notice.
3. Simulated patient-information extraction with editable fields.
4. Simulated ambulance selection and route visualisation on a map.
5. Simulated hospital filtering, ranking, and human approval.
6. An evaluation dashboard showing clearly-labelled *illustrative demo* values.

Nothing in this MVP diagnoses a patient, contacts a hospital, dispatches an
ambulance, or uses real patient data. The larger backend scaffold in the parent
repository (`src/triage`, FastAPI/FAISS/Whisper) is intentionally **not** used by
this stage; this folder is self-contained and can be deployed on its own.

## 2. Features

- **Emergency Control Center** — five metric cards, two Plotly charts, and an
  interactive recent-activity table with status colouring.
- **Emergency Input & Audio Processing** — Bangla text area, example-input
  button, WAV/MP3 upload, input validation, simulated-transcription message,
  processing status, and session history.
- **Patient Information Extraction** — deterministic keyword-based extraction
  (location, symptoms, age, consciousness, breathing), missing-field indicators,
  illustrative confidence, editable form, save, and human-review status.
- **Ambulance Routing & Optimization** — lists all ambulances, filters to
  available units, computes illustrative ETA/route cost, selects the lowest-ETA
  ambulance, and draws a simulated route on an interactive Folium map. A* and
  Dijkstra are shown as clearly-labelled placeholders (not implemented).
- **Hospital Recommendation** — deterministic filtering (ED status, capacity,
  required simulated facilities), ranking by illustrative travel time,
  recommended + alternative hospitals, eligibility explanations, and simulated
  **Approve / Reject** decisions stored in session state.
- **AI Evaluation Dashboard** — illustrative demo charts for WER, entity
  precision/recall/F1, route cost, A* vs. Dijkstra, tool-call accuracy,
  processing latency, and safety failures. These are demo values, **not**
  measured results.
- **Persistent safety banner** on every page, dark-navy professional theme, one
  navigation system (`st.navigation` + `st.Page`).

## 3. Technology Stack

| Layer | Used here |
|---|---|
| Language | Python 3.12 |
| UI | Streamlit 1.68 |
| Data | pandas, CSV |
| Charts | Plotly |
| Maps | Folium + streamlit-folium |
| Standard library | `pathlib`, `datetime`, `math`, `re`, `sys` |

Deliberately **not** used in this MVP: FastAPI, React/Next.js, PostgreSQL,
Docker, FAISS, sentence-transformers, Whisper, or any LLM API.

## 4. Project Structure

```text
visual-mvp/
├── app.py                          # Entry point: page config, theme, navigation
├── requirements.txt                # MVP dependencies
├── README.md
├── .gitignore
├── .streamlit/
│   └── config.toml                 # Dark-navy theme + usage-stats off
├── data/
│   ├── emergency_cases.csv         # 12 fictional cases
│   ├── ambulances.csv              # 8 fictional ambulances
│   └── hospitals.csv               # 4 fictional hospitals
├── utils/
│   ├── __init__.py
│   ├── layout.py                   # CSS, safety banner, cards, badges, headers
│   ├── data_loader.py              # Load + validate the CSV datasets
│   ├── dashboard.py                # Control Center metrics / recent table
│   ├── simulation.py               # Extraction, ETA, routing, hospital logic
│   ├── visualization.py            # Plotly chart builders + table styling
│   ├── maps.py                     # Folium map builder
│   └── evaluation.py               # Illustrative demo evaluation data
└── pages/
    ├── 1_Emergency_Control_Center.py
    ├── 2_Emergency_Input.py
    ├── 3_Patient_Extraction.py
    ├── 4_Ambulance_Routing.py
    ├── 5_Hospital_Recommendation.py
    └── 6_Evaluation_Dashboard.py
```

## 5. Installation Instructions (Windows)

### Prerequisites

- Windows 10/11
- Python 3.12 (standard CPython, e.g. from python.org or `winget install Python.Python.3.12`)
- VS Code (recommended)

> **Important (Windows + MSYS2):** a MinGW/MSYS2 Python reports a
> `mingw_x86_64_msvcrt_gnu` platform tag and cannot install standard
> `win_amd64` wheels for pandas/pyarrow/Streamlit. Use the official Windows
> Python 3.12 instead.

### Setup commands (PowerShell)

```powershell
# 1. Open the project folder
cd "D:\Multimodal Emergency Triage Agent\visual-mvp"

# 2. Create a virtual environment (if it does not exist)
python -m venv .venv

# 3. Activate it
.\.venv\Scripts\Activate.ps1

# 4. Confirm you are using the right interpreter
python -c "import sys; print(sys.executable)"
#    -> must end with: visual-mvp\.venv\Scripts\python.exe

# 5. Install dependencies
python -m pip install -r requirements.txt
```

If PowerShell blocks activation, run once:

```powershell
Set-ExecutionPolicy -Scope Process RemoteSigned
```

To leave the environment later:

```powershell
deactivate
```

In VS Code, select the interpreter `visual-mvp\.venv\Scripts\python.exe`
(`Ctrl+Shift+P` → **Python: Select Interpreter**) so new terminals activate it
automatically.

### Verify the setup

```powershell
python -c "import streamlit, pandas, plotly, folium, streamlit_folium; print('imports OK')"
python utils\data_loader.py
# -> [OK] emergency_cases: rows=12 ...
#    [OK] ambulances: rows=8 ...
#    [OK] hospitals: rows=4 ...
#    === Result: ALL VALID ===
```

## 6. How to Run the Application

From the `visual-mvp` folder (with the venv active):

```powershell
streamlit run app.py
```

Streamlit opens `http://localhost:8501`. You can also run from the repository root:

```powershell
streamlit run visual-mvp/app.py
```

To share on your local network (teammates on the same Wi-Fi/LAN):

```powershell
streamlit run app.py --server.address 0.0.0.0 --server.port 8501
```

Use the **Network URL** that Streamlit prints (e.g. `http://192.168.x.x:8501`).

## 7. The Six Pages

### 1. Emergency Control Center
Operational overview using the synthetic CSV datasets:
- Cards: Total Emergency Cases, Available Ambulances, Busy Ambulances, Total Hospitals, Awaiting Human Review.
- Charts: **Ambulance Availability** (vertical bars) and **Emergency Case Status** (horizontal bars).
- Status key badges and an interactive **Recent Emergency Activity** table (newest 8 cases, status-coloured), a "Show only cases awaiting human review" checkbox, and a **Refresh data** button.

### 2. Emergency Input & Audio Processing
- Bangla text area with a **Load example input** button
  (`আমার বাবা হঠাৎ বুকে ব্যথা নিয়ে পড়ে গেছেন। আমরা মিরপুর ১০ নম্বরে আছি।`).
- Optional WAV/MP3 upload. When a file is present the page shows:
  *"Audio uploaded successfully. Transcription is currently simulated. Whisper integration is not implemented."*
- **Process Emergency** creates a simulated case (`SIM-001`, `SIM-002`, ...) saved
  in `st.session_state["submitted_cases"]`; validation shows errors for empty or
  too-short text; a persistent processing-status panel and session history table
  are shown.

### 3. Patient Information Extraction
- Reads the latest session-submitted case (selectable if several exist).
- Deterministic keyword extraction of **Location**, **Reported symptoms**, **Age**,
  **Consciousness**, **Breathing status**; unknown values stay `Unknown`.
- Shows a results table with Extracted/Unknown indicators, missing-field chips,
  an **Illustrative Confidence** card (computed only as fields-found / 5), and a
  human-review badge.
- Editable form with **Save changes** and **Save & mark as reviewed**; edits and
  status are stored in session state per case.

### 4. Ambulance Routing & Optimization
- Resolves a simulated emergency location (session case → CSV case → default Mirpur 10).
- Lists all ambulances, then filters to `status == Available` only.
- Computes illustrative distance, route cost, and ETA; selects the available
  ambulance with the lowest illustrative ETA.
- Interactive **Folium** map with a red emergency marker, ambulance circle markers
  (green available, amber busy, red out of service), and a dashed simulated route.
- **A* vs. Dijkstra** section is explicitly labelled *not implemented* (placeholder only).

### 5. Hospital Recommendation
- Emergency department status, available capacity, and required facilities
  (multiselect, default `Emergency`) are checked deterministically.
- Evaluation table with eligibility (Eligible/Ineligible) and per-hospital
  explanations; eligible hospitals are ranked by illustrative travel time.
- Shows the **Recommended Hospital**, its details/explanation, and **Alternative
  Eligible Hospitals**.
- **Approve recommendation** / **Reject recommendation** buttons store the
  decision in session state and show the operator review status
  (Pending Review / Approved / Rejected).

### 6. AI Evaluation Dashboard
- Prominent warning that **all values are illustrative demo data**.
- Six summary cards and seven Plotly charts with explanations beside each:
  WER, entity Precision/Recall/F1, route cost, A* vs. Dijkstra, tool-call
  accuracy, latency, and safety failures.
- Static demo data only; no actual accuracy or clinical validation is claimed.

## 8. Synthetic Dataset Description

All data is fictional and lives in `data/`.

**`emergency_cases.csv`** — 12 fictional cases:
`case_id, reported_description, location, category, status, created_at, assigned_ambulance, recommended_hospital`
(Bangla and English descriptions; `assigned_ambulance` and `recommended_hospital`
may be blank for un-dispatched cases.)

**`ambulances.csv`** — 8 fictional ambulances:
`ambulance_id, ambulance_name, location, latitude, longitude, status, estimated_distance`
(5 Available, 2 Busy, 1 Out of Service).

**`hospitals.csv`** — 4 fictional hospitals:
`hospital_id, hospital_name, location, latitude, longitude, emergency_department_status, available_capacity, facilities`
(facilities are semicolon-separated; one hospital is Full with 0 capacity).

`utils/data_loader.py` loads and validates these files: required columns must
exist, and non-nullable columns must not be blank. You can edit the CSVs in
VS Code/Excel and click **Refresh data** (or refresh the page) to see changes.

## 9. Simulation Limitations

- Not a medical device; no diagnosis, no clinical validation, no real dispatch.
- Audio transcription is **simulated**; Whisper is not integrated.
- Extraction is deterministic keyword/regex matching, not an LLM.
- No real road-network graph; ETAs, route costs, and the dashed route curve are
  illustrative constants.
- A* and Dijkstra are **not implemented** (placeholders only).
- Hospital facility requirements and eligibility rules are simulated.
- Session state is in-memory per browser session only (a hard refresh resets it);
  submitted cases and review decisions are not written to the CSV files.
- Evaluation values are invented demo data.

## 10. Deployment (Streamlit Community Cloud)

**Live app:** <https://md-salman-rahman339-multimodal-emergency--visual-mvpapp-457ttz.streamlit.app/>

The app is deployed and running on Streamlit Community Cloud from this public
repository: `https://github.com/Md-Salman-Rahman339/Multimodal-Emergency-Triage-Agent`

`main` and `salman` both contain the full MVP. Push updates to the branch your
Streamlit Cloud app is connected to and it redeploys automatically. Streamlit
Cloud installs the `requirements.txt` next to the entrypoint
(`visual-mvp/requirements.txt`) and reads `visual-mvp/.streamlit/config.toml`.

To deploy a fresh copy:

1. Go to <https://share.streamlit.io> and sign in with GitHub.
2. Click **Create app** → **Yup, I have an app**.
3. Repository: `Md-Salman-Rahman339/Multimodal-Emergency-Triage-Agent`
4. Branch: `main`
5. Main file path: `visual-mvp/app.py`
6. (Optional) choose a custom subdomain, then click **Deploy!**

Or use the prefilled deploy link:
`https://share.streamlit.io/deploy?repository=Md-Salman-Rahman339/Multimodal-Emergency-Triage-Agent&branch=main&mainModule=visual-mvp/app.py`

The deployment needs the repository owner's Streamlit/GitHub login; the login
step has to be completed in a browser.

## 11. Future Development Roadmap

- Integrate real speech recognition (e.g. Whisper) and show editable transcripts.
- Replace keyword extraction with an LLM/structured-output adapter, keeping the
  same `extract_patient_info` interface and `Unknown` convention.
- Build a synthetic weighted road-network graph and implement deterministic
  **A\*** and **Dijkstra** for real route-cost comparison.
- Add a protocol-retrieval (RAG) layer with source attribution.
- Persist sessions/audit records (SQLite) and add authentication/roles.
- Add a real offline evaluation harness (WER, precision/recall/F1, latency,
  safety-failure checks) on separated development/test data.
- Integrate the Streamlit MVP with the larger FastAPI backend in `src/triage`.
