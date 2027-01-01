"""Three plants through the card road, by the board's own command (RB-1270): a card that sees the
next session is stopped by name, one of no skill gets nothing, and a true edge is let through."""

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
from lab import card_freeze, card_rows, judge_board, judge_counted, judge_results

DAYS = venues.sessions("US", date(2005, 1, 3), date(2025, 11, 13))
RAN = date(2026, 12, 22)
NO_SKILL = range(6)  #: markets with no memory the honest card is asked on
ROW = """card = "made-up/g1.md"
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
Grid = NDArray[np.float64]


class Prices:
    """A made-up store of one fund, whose run falls back by `memory` a day (none: a fund no rule of
    its own past can know), its dividend twin the same, and cash that earns a little. Each open is
    half way from the close before to the day's own, so a fill is never the close decided on."""

    def __init__(self, memory: float, seed: int) -> None:
        gone, line = 0.0, np.zeros(len(DAYS))
        draws = np.random.default_rng(seed).normal(0.0, 0.02 if memory else 0.01, len(DAYS))
        walk = np.cumsum(draws) if not memory else np.zeros(len(DAYS))
        for n, shock in enumerate(draws if memory else walk):
            gone = memory * gone + float(shock)
            line[n] = 100 * np.exp(gone + 0.0001 * n)
        cash = 80 * np.exp(np.arange(len(DAYS)) * 0.00005)
        self.held: dict[str, list[Bar]] = {}
        for fund, prices in (("SPY", line), ("SHY", cash)):
            self.held[fund] = self.held[fund + TAG] = _bars(prices)

    def __call__(self, line: Line) -> Sequence[Bar]:
        if line.symbol not in self.held:
            raise ValueError(f"{line.symbol} is not held")
        return self.held[line.symbol]

    traded = __call__


def _bars(closes: Grid) -> list[Bar]:
    opens = np.append(closes[:1], (closes[1:] + closes[:-1]) / 2)
    pence = [
        [Decimal(str(round(float(p), 2))) for p in day] for day in zip(opens, closes, strict=True)
    ]
    return [Bar(d, o, max(o, c), min(o, c), c, 1000) for d, (o, c) in zip(DAYS, pence, strict=True)]


def _sees(most: int | None) -> Callable[..., Grid]:
    """A card's rule that holds from the next open when the open after it is higher: on every such
    day, or on the `most` best of them alone."""

    def asked(_: card_rows.Row, series: Sequence[Sequence[Bar]], __: object) -> Grid:
        opens = np.array([float(bar.open) for bar in series[0]])
        gain = np.zeros(len(opens))
        gain[:-2] = opens[2:] / opens[1:-1] - 1
        floor = 0.0 if most is None else np.sort(gain)[-min(most, len(gain))]
        return (gain > max(floor, 0.0)).astype(np.float64)[:, None]

    return asked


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


def _asked(data: Path, prices: Prices) -> str:
    """The verdict the board's command keeps for the card on these prices."""
    judge_board.command(prices, RAN, only="g1", keep=data)
    return str(judge_results.newest(data)["g1"]["verdict"])


@pytest.mark.usefixtures("_card")
@pytest.mark.filterwarnings("ignore::pytest.PytestUnhandledThreadExceptionWarning")
def test_through_the_card_road_a_peeker_is_named_no_skill_gets_nothing_and_a_true_edge_passes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The honest card, filled at its own next opens, passes on a fund that falls back after it runs
    and is refused on every fund with no memory. The same card made to see the next session, on all
    its days or on its sixty best alone, is stopped by name and nothing is kept for it."""
    judge_counted.keep(tmp_path, judge_counted.mark(), {}, (), datetime(2026, 12, 22, tzinfo=UTC))
    for seed in NO_SKILL:
        assert _asked(tmp_path, Prices(0.0, seed)) == "refused", f"no skill, market {seed}"
    assert _asked(tmp_path, Prices(0.6, 1)) == "passed"
    kept = (tmp_path / judge_results.RESULTS).read_bytes()
    for most in (None, 60):
        monkeypatch.setattr(card_rows.Row, "asked", _sees(most))
        with pytest.raises(judge_board.Refused, match="g1: holdings by day .* on later days"):
            _asked(tmp_path, Prices(0.0, 1))
    assert (tmp_path / judge_results.RESULTS).read_bytes() == kept, "a peeker's answer was kept"
