# Local Development and Deployment

## Current Reality

The repo has no runnable API application, Streamlit workflow, SQLite schema, or FAISS build. The commands to install and test the scaffold are available; commands to start a functioning application are **TBD until entry points are implemented**. This guide describes the intended local-only setup and clearly marks future commands.

## Install and Verify the Current Scaffold

Windows PowerShell, from the repository root:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev,ui,eval]"
Copy-Item .env.example .env
ruff check .
ruff format --check .
mypy
pytest
```

Python 3.11 is recommended by repository workflow; package metadata permits `>=3.10,<3.13`. Store real secrets only in local environment settings and never commit `.env`. The current example values are placeholders. `LLM_PROVIDER`, model selection, and meaning/access-control behavior for `API_KEY` must be decided before integration; do not paste a real key into documentation, logs, or chat.

## Intended Local Process Layout (Future)

Once implemented, run FastAPI/Uvicorn and Streamlit as separate local processes, configured to use synthetic fixtures, a local SQLite file, and a rebuildable local FAISS index. The following are **illustrative future commands only**; `triage.api.main:app` and a working `app/app.py` UI do not currently exist:

```powershell
# Future, after the API app factory/module is implemented:
uvicorn triage.api.main:app --reload

# Future, after Streamlit pages are implemented:
streamlit run app/app.py
```

The exact module path, ports, CORS policy, API base URL, and health check remain TBD. Do not treat successful process startup as evidence of clinical safety or deployment readiness.

## Configuration and Operational Notes

- Use environment-backed settings; commit only `.env.example` with non-secret placeholders.
- First use of faster-whisper, Sentence Transformers, or an external LLM may download model data or incur provider cost. Pin model IDs/versions and disclose cache locations. Never check model weights/cache into Git.
- Restrict audio type, duration, and size; store temporary uploads outside the repository where possible, use randomized names, and delete them on success/failure. Current limit values are TBD and must be tested.
- Keep SQLite at the ignored `DB_PATH` location. Backups/migrations are local development concerns; do not commit database files. Do not run destructive migrations against important data without explicit review.
- Keep FAISS index files and model caches local/ignored; rebuild from versioned synthetic corpus and metadata. Record index/model versions for repeatability.
- Log request/correlation IDs and safe error codes, not secrets, raw audio, or unnecessary transcripts. Define retention before persistence is implemented.
- Local loopback is preferred. Authentication, TLS, rate limits, CORS, network exposure, deployment provider, and production readiness are unresolved and out of scope.

## Troubleshooting

Start with `docs/development/debugging-guide.md`; reproduce only with synthetic inputs. For dependency issues, record Python version and install command. For model-download or provider errors, redact keys and local paths before sharing logs. If a check fails, report the actual command and output; do not claim a passing run without evidence.