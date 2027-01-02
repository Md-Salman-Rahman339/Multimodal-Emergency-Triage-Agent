"""Shared helpers for deterministic graph search implementations."""

from __future__ import annotations

import time
from collections.abc import Mapping


def reconstruct_path(
    came_from: Mapping[str, str],
    source: str,
    target: str,
) -> list[str]:
    """Reconstruct the node path from ``source`` to ``target``."""
    path = [target]
    current = target
    seen = {target}
    while current != source:
        parent = came_from.get(current)
        if parent is None or parent in seen:
            raise ValueError("Broken predecessor chain during path reconstruction")
        path.append(parent)
        seen.add(parent)
        current = parent
    path.reverse()
    return path


def elapsed_ms(started_at: float) -> float:
    """Return non-negative elapsed milliseconds since ``started_at``."""
    return max(0.0, (time.perf_counter() - started_at) * 1000.0)


__all__ = ["elapsed_ms", "reconstruct_path"]
