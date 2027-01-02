"""A paper strategy's last sixty sessions are set beside the range its own history predicts: outside
it the nightly note names it for review, and nothing is stopped."""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from test_lab_death_watch import WIDE, WROTE
from test_lab_judge_top import BLEND, DAYS, NOW, _answer, _door

from desk import book, tickets
from desk.broker import Fill
from desk.command import ROOT
from desk.lines import Line
from desk.store import Bar
from lab import death_watch, judge_top, kill_board


def _moved(to: str) -> judge_top.Door:
    """The planted prices, the London line at this close for its last twenty sessions."""

    def door(line: Line) -> Sequence[Bar]:
        bars = list(_door(line))
        if line.symbol == "VUAG":
            at, flat = Decimal(to), Decimal(100)
            bars = [Bar(d, flat, flat, flat, flat, 0) for d in DAYS[:-20]]
            bars += [Bar(d, at, at, at, at, 0) for d in DAYS[-20:]]
        return bars

    return door


@pytest.mark.parametrize(
    ("to", "width", "held", "sold", "said"),
    [
        ("80", 0.05, 80, False, "-20.0%"),
        ("120", 0.05, 80, False, "+20.0%"),
        ("80", 0.3, 80, False, ""),
        ("80", 0.05, 40, False, ""),
        ("80", None, 80, False, "no predicted range kept"),
        ("80", 0.05, 70, True, "-20.0%"),
    ],
    ids=["below", "above", "inside", "too few sessions", "no range kept", "sold out, in cash"],
)
def test_a_paper_strategy_outside_its_predicted_range_is_named_for_review_and_not_stopped(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    to: str,
    width: float | None,
    held: int,
    sold: bool,
    said: str,
) -> None:
    """One share bought on its ticket at 100; its account beside the range kept for one share."""
    root, door, first = tmp_path / ROOT, _moved(to), DAYS[-held]
    _answer(tmp_path, BLEND, "survival")
    for day in DAYS[-held:]:
        book.record_rates(root, day, {"GBP": Decimal(1)})
    order = f"{first:%Y%m%d}-{tickets.FRONT}{BLEND}-VUAG"
    fills = [Fill("VUAG1.01", order, "VUAG", 1, Decimal(100), first)]
    if sold:
        fills.append(Fill("VUAG2.01", order, "VUAG", -1, Decimal(to), DAYS[-20]))
    book._record(root, fills)
    kill_board.keep(root, BLEND, replace(WIDE, ticket=kill_board.Deaths(0.9, 0.6, WROTE)))
    if width is not None:
        file = root / kill_board.DEATH_LINES_FILE
        kept = json.loads(file.read_text(encoding="utf-8"))
        on = date.isoformat(WROTE)
        kept[BLEND]["ticket_range"] = {"low": -width, "high": width, "sessions": 60, "written": on}
        file.write_text(json.dumps(kept), encoding="utf-8")

    judge_top.main(tmp_path, door, NOW)
    lines = capsys.readouterr().out.splitlines()
    words = ("for review", "no predicted range kept")
    named = [x for x in lines if BLEND in x and any(w in x for w in words)]
    assert len(named) == bool(said), f"wanted {said or 'nothing'}, told {named}"
    assert all(said in line for line in named), named
    assert ("for review" in " ".join(named)) is said.endswith("%")

    stops, unread, doubted = death_watch.stopped(root, [BLEND], door, DAYS[-1])
    assert (stops, unread, doubted) == ({}, {}, {}), "a range stopped a strategy"
