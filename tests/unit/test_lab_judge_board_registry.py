"""The board asks every rung the manifest names, and refuses to judge with a landed one left out."""

import tomllib
from datetime import date
from functools import partial
from pathlib import Path

import pytest

from desk.lines import Line
from desk.store import Bar
from lab import judge_board as jb

MANIFEST = Path(jb.__file__).parents[1] / "manifest" / "rungs.toml"


def test_the_board_asks_every_manifest_rung_and_refuses_to_judge_when_one_is_left_out(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The rungs the board asks are the manifest's, no more and no fewer; and with one rung's file
    landed but left out of what the board asks, the board refuses by that rung's name before it
    reads a price, so no strategy is ever judged by a ladder missing a rung."""
    modules = tomllib.loads(MANIFEST.read_text(encoding="utf-8"))["modules"]
    prefix = "lab/judge_rung_"
    named = {m.removeprefix(prefix).removesuffix(".py") for m in modules if m.startswith(prefix)}
    assert named == {r.name for r in jb.BOARD_RUNGS}

    read: list[str] = []

    def door(line: Line) -> list[Bar]:
        read.append(line.symbol)
        return []

    def judged_without(rung: str) -> list[str]:
        left = tuple(r for r in jb.BOARD_RUNGS if r.name != rung)
        said = []
        with monkeypatch.context() as patched:
            patched.setattr(jb, "BOARD_RUNGS", left)
            for judge in (
                partial(jb.rows, door, jb.funds(), date(2026, 12, 21)),
                partial(jb.command, door, date(2026, 12, 21)),
            ):
                try:
                    said.append(" ".join(judge()))
                except ValueError as why:
                    said.append(str(why))
        return said

    for rung in ("years", "stress"):
        for said in judged_without(rung):
            assert rung in said and not read, f"{rung} left out, and the board said: {said!r}"
