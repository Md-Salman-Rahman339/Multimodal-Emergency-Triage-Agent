# 19 - Deployment and Local Setup Guide

## 1. Deployment Scope

The full system targets **local execution** for academic demonstration and viva.
There is no production deployment, no public clinical service, and no container
orchestration in scope. A separate Stage 1 visual prototype is already deployed to
Streamlit Community Cloud (see README); that deployment is a visual demo only and
does not run the full AI backend.

Current repository state: backend contracts, settings, SQLite storage, data
validation/seed scripts and the FastAPI API shell are implemented and unit/API/
integration tested with fakes and temporary SQLite. The default `triage.api.main:app`
can start for `/docs`, health, resource/audit/evaluation-shell checks, but pipeline
routes return safe `503` until a real orchestrator is injected via `create_app`.
Real M2/M3/M4 adapters, the full dashboard, index builder, evaluation runner and
full-system fixtures remain pending; running `validate_data.py` now reports missing
fixtures as expected.

## 2. Requirements

- Windows 10/11 (primary), macOS/Linux supported with equivalent commands.
- Python **3.11** recommended (project CI uses 3.11; `pyproject.toml` permits
  `>=3.10,<3.13`).
- Git.
- VS Code (optional).
- Disk space for models (faster-whisper model size dependent; embedding model
  ~1 GB for e5-base) and synthetic index/DB artifacts.
- CPU sufficient for local small models; no GPU required. Record hardware for
  latency reporting.
- Optional `ffmpeg`/`soundfile` extras if non-WAV decoding is used; verify install
  before relying on MP3 upload.

## 3. Fresh Clone Setup (Windows PowerShell)

```powershell
git clone https://github.com/Md-Salman-Rahman339/Multimodal-Emergency-Triage-Agent.git
cd "Multimodal-Emergency-Triage-Agent"

python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev,ui,eval]"

Copy-Item .env.example .env
# edit .env locally; never commit it
```

If PowerShell blocks activation: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`
(documented team decision) or use `.\.venv\Scripts\python.exe`.

For Windows, avoid MSYS2/MinGW Python for wheel compatibility; use official
python.org Python 3.11 as noted in `visual-mvp/README.md`.

## 4. Environment Variables

From `.env.example` (placeholders only; no secrets in Git):

| Variable | Purpose | Default / validation |
|---|---|---|
| `LLM_PROVIDER` | Which LLM adapter to use | `provider-neutral` placeholder; non-empty; team must choose |
| `LLM_API_KEY` | Provider secret | local secret only; masked `SecretStr`; blank becomes `None` |
| `LLM_MODEL` | Model identifier | `replace-me` until provider chosen; non-empty |
| `WHISPER_MODEL_SIZE` | faster-whisper size | `small`; non-empty lowercase token; `base` for low RAM |
| `EMBEDDING_MODEL` | Embedding model | `intfloat/multilingual-e5-base`; non-empty |
| `DB_PATH` | SQLite path | `./data/triage.sqlite3`; non-empty file path, not a directory |
| `API_KEY` | Optional backend API auth placeholder | not used yet; masked `SecretStr`; never hardcode |
| `ESCALATION_CONFIDENCE_THRESHOLD` | Policy threshold for review flags | `0.7`; validated `0.0-1.0`; not a calibrated clinical probability |
| `LOG_LEVEL` | Logging level | `INFO`; allowed `DEBUG`/`INFO`/`WARNING`/`ERROR`/`CRITICAL` |
| `TOP_K` | RAG top-K | `4`; validated `1-20` |
| `MAX_UPLOAD_MB` | Audio upload limit | `25`; validated `1-100` |
| `MAX_AUDIO_SECONDS` | Audio duration limit | `120`; validated `1-600` |
| `API_BASE_URL` | Dashboard/client base URL | `http://127.0.0.1:8000`; validated HTTP(S) URL with host |
| `ALLOW_LLM_EXPLANATION` | Opt-in LLM explanation flag | `false`; default safe deterministic mode |

These settings are implemented in `src/triage/config/settings.py` with tests in
`tests/unit/test_settings.py`. Environment variables override `.env` values;
unrelated environment keys are ignored. Secrets use `SecretStr` and are masked in
representations, logs and JSON dumps; validation errors do not include input values.
`LLM_TIMEOUT_SECONDS`, `INDEX_DIR`, `PROTOCOL_DIR`, `WHISPER_DEVICE` and
`WHISPER_COMPUTE_TYPE` remain future adapter settings, not part of M1-03.

Never log keys; never commit `.env`; `.gitignore` ignores it and
`scripts/check_sensitive_files.py` blocks staged secrets/artifacts.

## 5. Quality Checks

```powershell
ruff check .
ruff format --check .
mypy
pytest
pytest -m "not slow"
python scripts/check_sensitive_files.py
```

CI (`.github/workflows/ci.yml`) runs Ruff, format check, MyPy and offline pytest on
pull requests and pushes to `develop`/`main` using Python 3.11. The current repo's
default branch is `main`; the workflow does not trigger on `salman` only.

## 6. Running the Stage 1 Visual MVP (Implemented)

```powershell
cd visual-mvp
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
streamlit run app.py
```

Live deployment:
<https://md-salman-rahman339-multimodal-emergency--visual-mvpapp-457ttz.streamlit.app/>.
This app is self-contained, uses CSV data, and shows illustrative evaluation values
clearly labelled as demo.

## 7. Running the Full System (Target Commands)

Once implemented, expected local commands:

```powershell
# 1. Prepare synthetic data and database (schema-only works before fixtures exist)
python scripts/seed_db.py --init-only
python scripts/validate_data.py --data-dir data
python scripts/seed_db.py --data-dir data

# 2. Build retrieval index (requires model download)
python scripts/build_index.py --corpus data/protocols --out data/index

# 3. Start API
$env:PYTHONPATH = "src"
uvicorn triage.api.main:app --reload --host 127.0.0.1 --port 8000

# 4. Start dashboard (second terminal)
$env:API_BASE_URL = "http://127.0.0.1:8000"
streamlit run app/app.py

# 5. Run evaluation
python scripts/run_evaluation.py --split test --out experiments/run+001
```

Run `http://127.0.0.1:8000/docs` for OpenAPI docs when the API exists. These
commands are targets; current entry points raise/placeholder and must not be
presented as working.

## 8. Model and Artifact Caching

- Model caches (Hugging Face/Sentence Transformers/faster-whisper) live outside Git
  in user cache or `model_cache/` (gitignored).
- FAISS index, SQLite DB, audio files, and raw experiment artifacts are gitignored.
- Rebuild steps are deterministic from tracked corpus/scripts and recorded model IDs.
- Document first-run download sizes and offline usage.

## 9. Deployment Options (Academic Only)

| Option | Suitability | Notes |
|---|---|---|
| Local Windows demo | Primary | Offline-capable; recommended for viva |
| Streamlit Community Cloud | `visual-mvp/` only | Already done; limited RAM/network; not for full backend |
| Single VM/container | Optional future | Only with documented need for CPU/RAM or remote access; not required |
| Docker/Kubernetes/PostgreSQL | Out of scope | Do not add without supervisor-approved justification |

If the supervisor requests a hosted full demo later: deploy API + UI on a controlled
host with synthetic data only, no real user data, explicit disclaimer, and documented
security review. Do not claim production readiness.

## 10. Final Release Checklist

- [ ] `ruff check .`, `ruff format --check .`, `mypy`, `pytest` pass locally and CI.
- [ ] Fresh clone setup works on a clean machine.
- [ ] `.env.example` complete; no `.env` tracked; secret scan passes.
- [ ] No audio, DB, index, model weights, or raw experiment artifacts tracked.
- [ ] `README.md` status table matches [project-status.md](project-status.md).
- [ ] Measured evaluation artifacts exist before citing any metric.
- [ ] Demo uses synthetic inputs only and shows the disclaimer.
- [ ] Tag a release (`v0.x.y`) and record commit hash in report.
