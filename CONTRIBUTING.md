# Contributing

All contributions must preserve the academic-simulation boundary: no real dispatch, real patient data, credentials, or unmeasured performance claims.

## Quick Start for Teammates

1. Clone the repository and enter its directory.
2. Create and activate a Python 3.11 virtual environment.

   ```powershell
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   ```

3. Install the project and development extras:

   ```powershell
   python -m pip install -e ".[dev,ui,eval]"
   ```

4. Copy `.env.example` to `.env` and set local placeholders as needed. Do not add `.env` to Git.
5. Run checks locally:

   ```powershell
   ruff check .
   ruff format --check .
   mypy
   pytest
   ```

## Branch and Review Process

Update `develop`, then create a focused `feat/<module>-<topic>`, `fix/<topic>`, `docs/<topic>`, or `test/<topic>` branch. Make small Conventional Commits, push the topic branch, and open a PR into `develop`. Do not push directly to `main` or `develop`; do not force-push shared branches. Use squash merge after review. `core/` and `config/` changes require two team reviews; all other PRs require one.

PRs must pass offline tests, Ruff, and MyPy; add tests for behavior changes; update relevant docs; and contain no secrets, real patient data, audio samples, databases, model weights, or generated indexes. See `docs/TEAM_GUIDE.md` for ownership and milestones.