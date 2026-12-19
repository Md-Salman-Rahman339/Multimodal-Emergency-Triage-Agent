"""Reject staged secrets and generated datasets, databases, and model files."""

from __future__ import annotations

import subprocess
import sys
from pathlib import PurePosixPath

BLOCKED_SUFFIXES = {
    ".sqlite",
    ".sqlite3",
    ".db",
    ".faiss",
    ".index",
    ".bin",
    ".safetensors",
    ".pt",
    ".pth",
    ".onnx",
    ".gguf",
}


def is_sensitive(path: str) -> bool:
    candidate = PurePosixPath(path)
    name = candidate.name.lower()
    parts = {part.lower() for part in candidate.parts}

    if name == ".env" or (name.startswith(".env.") and name != ".env.example"):
        return True
    if "audio" in parts and name != ".gitkeep":
        return True
    if candidate.suffix.lower() in BLOCKED_SUFFIXES:
        return True
    return bool(parts & {"models", "model_cache", "huggingface"})


def main() -> int:
    result = subprocess.run(
        ["git", "diff", "--cached", "--name-only", "-z"],
        check=True,
        capture_output=True,
    )
    staged_paths = result.stdout.decode("utf-8", errors="surrogateescape").split("\0")
    blocked = [path for path in staged_paths if path and is_sensitive(path)]

    if blocked:
        print("Refusing to commit sensitive/generated files:", file=sys.stderr)
        print("\n".join(blocked), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
