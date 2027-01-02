"""At the hand-off the range predicted for a strategy's one-share tickets is written beside its stop
lines, once, and moves none of them."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from test_lab_judge_handoff import (  # noqa: F401 - the fixtures, by these names
    DAY,
    RECORD,
    _falling,
    filed_before,
    home,
)
from test_lab_judge_trial import AFTER, _answer

from desk import book, tickets
from desk.broker import Fill
from desk.command import ROOT
from desk.lines import LINES
from lab import judge_handoff, kill_board
from lab.judge_final import Verdict

NAME, SESSIONS = "dual_momentum", 60
WHOLE = [100 * 1.001**n + 5.0 * (n % 7) for n in range(120)]
ONE_SHARE = [100 * 1.003**n + 9.0 * (n % 11) for n in range(120)]


@pytest.mark.usefixtures("filed_before")
def test_the_range_of_one_share_tickets_is_written_once_beside_the_stop_lines(
    home: Path,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Made from the one-share history at the first hand-off; made later for a strategy that bought
    before there was one; never made anew; a history too short for it is told by name."""
    root, door = home / ROOT, _falling()
    file = root / kill_board.DEATH_LINES_FILE
    file.unlink()
    _answer(home, Verdict.PAPER_TRIAL, ("luck",), 3.2, NAME)
    record = replace(RECORD, closes=WHOLE, ticket_closes=ONE_SHARE)
    monkeypatch.setattr(judge_handoff, "_record", lambda *_: record)
    judge_handoff.hand(home, door, AFTER)
    first = json.loads(file.read_text(encoding="utf-8"))
    assert "ticket_range" in first[NAME], f"no one-share range beside {sorted(first[NAME])}"

    worth = np.array(ONE_SHARE)
    low, high = np.quantile(worth[SESSIONS:] / worth[:-SESSIONS] - 1, (0.05, 0.95))
    made = first[NAME]["ticket_range"]
    assert (made["low"], made["high"]) == (pytest.approx(low), pytest.approx(high))
    assert (made["sessions"], made["written"]) == (SESSIONS, DAY.isoformat())
    assert made != first[NAME]["range"], "the whole account's range was written twice"

    earlier = json.loads(json.dumps(first))
    del earlier[NAME]["ticket_range"]
    file.write_text(json.dumps(earlier), encoding="utf-8")
    (vusa,) = {line for line in LINES if line.symbol == "VUSA"}
    order = f"{DAY:%Y%m%d}-{tickets.FRONT}{tickets.said(NAME)}-VUSA"
    book._record(root, [Fill("VUSA1.01", order, "VUSA", 1, door(vusa)[-1].close, DAY)])

    short = replace(record, ticket_closes=ONE_SHARE[:70])
    monkeypatch.setattr(judge_handoff, "_record", lambda *_: short)
    doubts = dict[str, str]()
    told = judge_handoff.hand(home, door, AFTER, doubts)
    assert any(s.startswith(f"{NAME}: no one-share range") for s in told), told
    assert NAME not in doubts
    assert json.loads(file.read_text(encoding="utf-8")) == earlier

    monkeypatch.setattr(judge_handoff, "_record", lambda *_: record)
    judge_handoff.hand(home, door, AFTER)
    assert json.loads(file.read_text(encoding="utf-8")) == first, "a strategy that bought has none"

    before = file.read_bytes()
    other = replace(RECORD, closes=ONE_SHARE, ticket_closes=WHOLE)
    monkeypatch.setattr(judge_handoff, "_record", lambda *_: other)
    judge_handoff.hand(home, door, AFTER)
    assert file.read_bytes() == before, "a further night wrote it anew"
