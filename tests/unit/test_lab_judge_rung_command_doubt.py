"""A price nobody can believe gives its strategies no verdict until it is checked (RB-1270)."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import numpy as np
import pytest
from numpy.typing import NDArray

from desk import venues
from desk.lines import TAG, Line
from desk.store import Bar
from lab import (
    card_freeze,
    card_rows,
    judge_board,
    judge_counted,
    judge_results,
    judge_rung_command,
    judge_trial,
)

FIRST, LAST, RAN = date(2013, 1, 2), date(2025, 11, 13), date(2026, 12, 22)
DAYS = venues.sessions("US", FIRST, LAST)
Grid = NDArray[np.float64]
AT = 1600  #: the session the fault is put in at
ROW = """card = "reversal/made-up.md"
card_sha256 = "abc"
lines = ["SPY"]
when = "every_close"
fill = "next_open"
prices = "as_traded"
entry = "close_lowest_of"
exit = "close_highest_of"
stop = "no_stop"
filter = "no_filter"
params = { entry = { n = 3 }, exit = { n = 3 } }
[[cases]]
closes = [10, 9, 8, 9, 10, 11]
wants = [0, 0, 1, 0, 0, 0]
"""


def _line(seed: int = 1) -> Grid:
    """A made-up fund's closes, that fall back after they run; no day moves it by a tenth."""
    gone, line = 0.0, np.zeros(len(DAYS))
    for n, shock in enumerate(np.random.default_rng(seed).normal(0.0, 0.025, len(DAYS))):
        gone = 0.77 * gone + float(np.clip(shock, -0.05, 0.05))
        line[n] = 100 * np.exp(gone + 0.0001 * n)
    return line


def _times(from_: int, to: int | None, by: float) -> Callable[[Grid], None]:
    """Prices from one session to another multiplied by a number."""

    def made(line: Grid) -> None:
        line[from_:to] *= by

    return made


def _stuck(line: Grid) -> None:
    line[AT : AT + 40] = line[AT]


#: each fault the audit put into the prices and nothing noticed: what it does to the fund's closes
#: as traded, then to those with its dividends in
FAULTS: dict[str, tuple[Callable[[Grid], None] | None, Callable[[Grid], None] | None]]
FAULTS = {
    "a four for three split nobody mended": (_times(AT, None, 0.75), _times(AT, None, 0.75)),
    "a day a third too low, then back": (_times(AT, AT + 1, 0.7), _times(AT, AT + 1, 0.7)),
    "a day a fifth too high, then back": (_times(AT, AT + 1, 1.2), _times(AT, AT + 1, 1.2)),
    "a price that stood still for forty days": (_stuck, _stuck),
    "one day on which the two series disagree": (None, _times(AT, AT + 1, 1.04)),
}


class Prices:
    """A made-up store: the fund, its dividend twin, cash that earns, and, where told, a second
    broad fund that fell on the same day."""

    def __init__(self, fault: str = "", beside: float | None = None) -> None:
        traded, full = _line(), _line()
        for line, done in zip((traded, full), FAULTS.get(fault, (None, None)), strict=True):
            if done is not None:
                done(line)
        cash = 80 * np.exp(np.arange(len(DAYS)) * 0.0001)
        lines = {"SPY": traded, "SPY" + TAG: full, "SHY": cash, "SHY" + TAG: cash}
        if beside is not None:
            other = _line(2)
            other[AT:] *= beside
            lines |= {"EFA": other, "EFA" + TAG: other}
        self.held = {name: self._bars(line) for name, line in lines.items()}

    @staticmethod
    def _bars(line: Grid) -> list[Bar]:
        cents = [Decimal(str(round(float(p), 2))) for p in line]
        return [Bar(d, c, c, c, c, 1000) for d, c in zip(DAYS, cents, strict=True)]

    def __call__(self, line: Line) -> Sequence[Bar]:
        if line.symbol not in self.held:
            raise ValueError(f"{line.symbol} is not held")
        return self.held[line.symbol]

    traded = __call__


@pytest.fixture
def _card(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The made-up card's row, confirmed and frozen as it stands, and a board of proved rungs."""
    cards = tmp_path / "cards"
    cards.mkdir()
    for module in (card_rows, card_freeze):
        monkeypatch.setattr(module, "CARDS", cards)
    monkeypatch.setattr(card_freeze, "FROZEN_ROWS", tmp_path / "rows.txt")
    monkeypatch.setattr(judge_board, "_up", lambda: judge_board.BOARD_RUNGS)
    (cards / "g1.toml").write_text(ROW, encoding="utf-8")
    frozen = f'[rows]\ng1 = "{card_freeze.mark("g1")}"\n[confirmed]\ng1 = "abc"\n'
    card_freeze.FROZEN_ROWS.write_text(frozen, encoding="utf-8")


@pytest.mark.usefixtures("_card")
def test_a_price_nobody_can_believe_gives_no_verdict_and_a_true_fall_is_let_through(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The board's own command on one made-up card, its answers kept. Each of five faults in its
    fund's prices: no verdict, no paper, and the row names the fund and the day. The same fall of a
    quarter is judged as any day when the desk's record holds it as true, or when another broad
    fund fell with it, and not when that other fund stood."""
    judge_counted.keep(tmp_path, judge_counted.mark(), {}, (), datetime(2026, 12, 22, tzinfo=UTC))

    def asked(prices: Prices) -> tuple[str, str]:
        said = judge_board.command(prices, RAN, only="g1", keep=tmp_path)[0]
        return said, str(judge_results.newest(tmp_path)["g1"]["verdict"])

    assert asked(Prices())[1] == "paper trial"
    passed_over = []
    for fault in FAULTS:
        said, verdict = asked(Prices(fault))
        seen = verdict == "unproven" and "SPY" in said and not judge_trial.on_trial(tmp_path)
        named = any(str(day) in said.partition("; told: ")[2] for day in DAYS[AT : AT + 40])
        passed_over += [] if seen and named else [fault]
    assert passed_over == [], "a false price was judged as a true one"

    fell = Prices("a four for three split nobody mended")
    close = fell.held["SPY"][AT].close
    with monkeypatch.context() as patch:
        kept = {"SPY": {DAYS[AT]: close}}
        patch.setattr(judge_rung_command, "confirmed", lambda fund: kept.get(fund, {}))
        assert asked(fell)[1] != "unproven", "a fall on the desk's record waits for ever"
    assert asked(Prices("a four for three split nobody mended", beside=0.85))[1] != "unproven"
    assert asked(Prices("a four for three split nobody mended", beside=1.0))[1] == "unproven"


def test_a_price_standing_still_is_refused_unless_cash_and_a_fall_is_shared_the_same_way() -> None:
    """Twenty sessions without a move are refused for a fund and not for cash; a rise of another
    fund shares no fall, one going the same way by a third as much or more shares it (RB-1270)."""
    days = [str(day) for day in DAYS[:60]]
    refused = judge_rung_command.unexplained(days, [100.0] * 60, {}, cash=False)
    assert refused is not None and refused.day == days[judge_rung_command.FLAT_SESSIONS]
    flat = [100.0] * 60
    assert judge_rung_command.unexplained(days, flat, {}, cash=True) is None
    moving = [100.0 + k % 2 for k in range(60)]
    assert judge_rung_command.unexplained(days, moving, {}, cash=False) is None
    assert not judge_rung_command._went_with(0.75, [1.15])  #: a rise shares no fall
    assert judge_rung_command._went_with(0.75, [0.85])


def test_closes_with_dividends_in_may_rise_by_a_payout_and_no_more() -> None:
    """A rise of the ratio between closes with dividends in and as traded, by a payout, is a
    dividend's; by more, on a day, it is not (RB-1270)."""

    def bars(closes: tuple[int, ...]) -> list[Bar]:
        return [Bar(day, *(Decimal(c),) * 4, 1000) for day, c in zip(DAYS, closes, strict=False)]

    traded = bars((100, 100, 100))
    assert judge_rung_command._apart(traded, bars((100, 104, 104))) is None
    assert judge_rung_command._apart(traded, bars((100, 120, 120))) is not None
