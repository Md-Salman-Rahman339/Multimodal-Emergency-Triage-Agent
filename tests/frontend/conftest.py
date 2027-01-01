"""Ensure repository-root and frontend-test imports work."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
FRONTEND_DIR = Path(__file__).resolve().parent
for _path in (ROOT_DIR, FRONTEND_DIR):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))
