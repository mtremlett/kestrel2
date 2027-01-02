"""The plain four-asset holding's replay and its swing, written down before it trades (RB-1010)."""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk.lines import TAG, TRADED, Line
from desk.store import Bar

SWINGS = {"VUAG": 0.1, "SGLN": 0.2, "CMOD": 0.2, "IDTL": 0.4}
DAYS = [d for n in range(760) if (d := date(2024, 1, 1) + timedelta(n)).weekday() < 5]
RATES = dict.fromkeys(DAYS, Decimal("0.8"))  #: pounds a dollar, the same every day


def _bars(yearly: float) -> list[Bar]:
    """A line up one day and down the next by the daily move its yearly swing is made of."""
    price, out = 100.0, list[Bar]()
    for n, on in enumerate(DAYS):
        p = Decimal(str(round(price, 4)))
        out.append(Bar(on, p, p, p, p, 10**7))
        price *= 1 + yearly / 252**0.5 * (1 if n % 2 == 0 else -1)
    return out


def _door(held: dict[str, list[Bar]]) -> Callable[[Line], Sequence[Bar]]:
    def door(line: Line) -> Sequence[Bar]:
        """The history's one door: every line, and its dividends-in twin but the commodities'."""
        if line.symbol == f"CMOD{TAG}":
            raise ValueError(f"{line.symbol} is not held")
        return held[line.symbol.removesuffix(TAG)]

    return door


#: pounds of 4, 2, 2 and 1, all moving together: 4x10 + 2x20 + 2x20 + 1x40, over 9
INVESTED = (4 * 0.1 + 2 * 0.2 + 2 * 0.2 + 1 * 0.4) / 9


def test_lines_of_a_known_swing_replay_to_that_swing_and_it_is_kept_once_with_its_date(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    held = {symbol: _bars(swing) for symbol, swing in SWINGS.items()}
    door = _door(held)
    from lab import balanced_replay

    assert balanced_replay.main([str(tmp_path)], door=door, rates=RATES) == 0
    path = tmp_path / "judge" / "balanced_replay.json"
    first = path.read_bytes()
    kept = json.loads(first)
    assert kept["yearly_swing_of_invested"] == pytest.approx(INVESTED, rel=0.05)
    #: the pot less 2 in 100 kept as cash and the zoo's 5,000: 224,320 of 234,000 pounds
    assert kept["yearly_swing_of_capital"] == pytest.approx(224_320 / 234_000 * INVESTED, rel=0.05)
    assert kept["costs_pounds"] > 0
    assert kept["dividends_missing"] == ["CMOD"] and kept["stopped"] == []
    assert date.fromisoformat(kept["made"]) and kept["last"] == DAYS[-1].isoformat()
    assert "CMOD" in capsys.readouterr().out
    held["VUAG"] = _bars(0.5)
    assert balanced_replay.main([str(tmp_path)], door=door, rates=RATES) == 1
    assert path.read_bytes() == first  #: what was predicted is never written over


def test_a_line_falling_through_its_stop_is_sold_there_and_out_till_the_month_end(
    tmp_path: Path,
) -> None:
    """VUAG falls 12% on 11 June 2025, through its 10% stop, then doubles: held, the doubling
    alone would treble the swing; sold at the open under its stop, out till the month end, the
    swing stays under the three other lines' own (1x20 + 1x20 + 0.5x40, over 2.5, as VUAG's
    later weight shrinks by its jumps)."""
    held = {symbol: _bars(swing) for symbol, swing in SWINGS.items()}
    k = DAYS.index(date(2025, 6, 11))
    held["VUAG"] = [
        Bar(b.day, p, p, p, p, b.volume)
        for n, b in enumerate(held["VUAG"])
        for p in [b.close * (1 if n < k else Decimal("0.88") if n == k else 2)]
    ]
    from lab import balanced_replay

    assert balanced_replay.main([str(tmp_path)], door=_door(held), rates=RATES) == 0
    kept = json.loads((tmp_path / "judge" / "balanced_replay.json").read_bytes())
    assert kept["stopped"] == [["VUAG", "2025-06-11"]]
    assert INVESTED < kept["yearly_swing_of_invested"] < (0.2 + 0.2 + 0.5 * 0.4) / 2.5
    #: CMOD falls 1% in dollars, short of its trail, as the pound gains 6%: a pound price 7% down
    held["VUAG"], cmod = _bars(0.1), _bars(0.2)
    held["CMOD"] = [
        Bar(b.day, p, p, p, p, b.volume)
        for n, b in enumerate(cmod)
        for p in [b.close * (1 if n < k else Decimal("0.99"))]
    ]
    moved = {d: Decimal("0.752") if d >= DAYS[k] else r for d, r in RATES.items()}
    assert balanced_replay.main([str(tmp_path / "fx")], door=_door(held), rates=moved) == 0
    assert json.loads((tmp_path / "fx/judge/balanced_replay.json").read_bytes())["stopped"] == []


def test_the_replay_invests_the_whole_pot_as_paper_does() -> None:
    """Each day's gain is counted twice over the same pounds, of the money in the four lines and
    of the whole pot, so one over the other is the share of the pot that was invested that day."""
    from lab import balanced_replay

    bars = {symbol: _bars(swing) for symbol, swing in SWINGS.items()}
    lines = {line.symbol: line for line in TRADED if line.symbol in SWINGS}
    run = balanced_replay.replay(lines, bars, RATES)
    assert run.stopped == [] and len(run.capital) > 200
    held = [pot / four for four, pot in zip(run.invested, run.capital, strict=True)]
    assert min(held) >= 0.95, f"only {min(held):.0%} of the pot was invested"
    assert max(held) <= 1, f"{max(held):.0%} of the pot was invested: more than it holds"
    #: the stops move up as paper's do: a 4% fall is under the trail, and a 2% slip after a 6%
    #: rise is under the gain's lock on the widest-swinging line, neither a tenth under its buy
    k = DAYS.index(date(2025, 6, 11))
    for symbol, steps in (("VUAG", ("0.96",)), ("IDTL", ("1.08", "1.02"))):
        moved = bars[symbol][:k]
        for n, b in enumerate(bars[symbol][k:]):
            p = b.close * Decimal(steps[min(n, len(steps) - 1)])
            moved.append(Bar(b.day, p, p, p, p, b.volume))
        run = balanced_replay.replay(lines, {**bars, symbol: moved}, RATES)
        assert run.stopped[:1] == [(symbol, DAYS[k + len(steps) - 1].isoformat())]
