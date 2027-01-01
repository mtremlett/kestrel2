"""RB-1118: the best five are kept for each of the four kinds of weather; today's kind trades."""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from test_lab_judge_top import BLEND, DAYS, NOW, _answer

from desk.lines import TAG, Line
from desk.store import Bar
from lab import judge_board, judge_counted, judge_top

KINDS = {"up", "down", "choppy", "high swing"}
#: how the shares end: (sessions, drift a day, swing a day); the first stretch is a long calm climb
CLIMB = (560, "0.002", "0.001")
ENDS = {
    "up": (60, "0.002", "0.0009"),
    "choppy": (60, "0", "0.0008"),
    "high swing": (30, "0", "0.04"),
    "down": (120, "-0.004", "0.0007"),
}


def _door(end: str) -> Callable[[Line], Sequence[Bar]]:
    """The first two funds, both of shares, climb and then end as told; every other fund stands."""
    closes = [Decimal(100)]
    for sessions, drift, swing in (CLIMB, ENDS[end]):
        for _ in range(sessions):
            move = Decimal(swing) if len(closes) % 2 else -Decimal(swing)
            closes.append(round(closes[-1] * (1 + Decimal(drift) + move), 4))
    days = [DAYS[0] + timedelta(n) for n in range(len(closes))]
    shares = {fund.symbol for fund in judge_board.funds()[:2]}

    def door(line: Line) -> Sequence[Bar]:
        rides = line.symbol.removesuffix(TAG) in shares
        at = closes if rides else [Decimal(100)] * len(closes)
        return [Bar(day, c, c, c, c, 1) for day, c in zip(days, at, strict=True)]

    return door


@pytest.mark.parametrize("end", ENDS)
def test_the_best_five_are_kept_for_each_of_four_kinds_and_todays_kind_trades(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], end: str
) -> None:
    judge_counted.keep(tmp_path, judge_counted.mark(), {}, (), NOW)
    _answer(tmp_path, BLEND, "luck")
    judge_top.main(tmp_path, _door(end), NOW)
    said = capsys.readouterr().out
    kept = tmp_path / judge_top.TOP_KEPT
    row = json.loads(kept.read_text(encoding="utf-8"))
    assert row["weather"] == end, "the weather now is one of the four kinds"
    assert set(row["in"]) == KINDS, "five places are kept for each kind"
    assert " of 4 kinds of weather short of five" in said.splitlines()[0]
    assert f"{end.upper()} (the weather now)" in said
    assert said.count("(not the weather now)") == 3
    # a climb on calm days earns in `up`, never told as another kind's figure
    assert row["figures"][BLEND]["up"] > 0 and row["in"]["up"] == [BLEND]
    if end in ("up", "choppy"):
        assert "down" not in row["figures"][BLEND], "no day of the climb was named down"
    # who is placed in today's kind may trade, and who is placed in any other may not
    day = DAYS[0] + timedelta(CLIMB[0] + ENDS[end][0])
    for kind in KINDS:
        placed = {name: [BLEND] if name == kind else [] for name in KINDS}
        kept.write_text(json.dumps(row | {"in": placed}) + "\n", encoding="utf-8")
        assert judge_top.on_trial(tmp_path, day) == ((BLEND,) if kind == end else ())
