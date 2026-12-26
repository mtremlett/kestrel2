"""The pre-flight keeps a typed verdict beside its printed line, each check's reason whole."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import test_command as tc

from desk import command


def test_the_preflight_keeps_a_typed_verdict_whole_however_long_a_reason(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """21 Dec a long red pushed the paper account's sentence past the kept length and every round
    was held; the kept verdict names each check, ready or not, with its reason in full."""
    tc._world(monkeypatch)
    why = "it is not the desk's book: VHYG: an order resting " + "x" * 10_000

    def wrong_book(*_: object) -> str:
        raise ValueError(why)

    monkeypatch.setattr(command, "_account", wrong_book)
    tc._bare(tmp_path, tc.MON, "--preflight", **tc.KEYS)
    path = tmp_path / "desk" / "preflight.json"
    assert path.exists(), "the pre-flight kept no verdict beside its line"
    kept = json.loads(path.read_text(encoding="utf-8"))
    assert kept["day"] == "2026-11-16" and "at" in kept, kept.keys()
    assert kept["ready"] is False, "a wrong paper account kept as ready"
    checks = {one["name"]: one for one in kept["checks"]}
    account = checks["the paper account"]
    assert account["ready"] is False and why in account["reason"], "the reason cut or lost"
    assert checks["the email"]["ready"] is True, checks["the email"]
