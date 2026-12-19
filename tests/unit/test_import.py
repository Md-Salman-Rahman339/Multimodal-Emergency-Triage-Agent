"""Verify the package can be imported without external services."""

import triage


def test_triage_package_imports() -> None:
    assert triage.__name__ == "triage"
