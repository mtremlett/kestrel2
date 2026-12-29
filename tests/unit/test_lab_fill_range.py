"""Paper fills at a price their line never traded at that day, named each night (RB-1140)."""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars, book, keeper, order_times
from desk.broker import Fill
from desk.lines import LINES
from desk.spans import Five
from lab import cost_drift, fill_range


def test_the_nightly_command_names_each_fill_outside_its_days_range(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Under the day's low and over its high are named; at the edge is not; no bar yet waits."""
    line, day, at = LINES[0], date(2026, 12, 3), datetime(2026, 12, 3, 9, 0, tzinfo=UTC)
    (tmp_path / "desk").mkdir()
    lows_highs = [tuple(map(Decimal, p)) for p in ((318, 330), (320, 350), (325, 340))]
    held = [
        Five(at + timedelta(minutes=5 * n), low, high, low, high, 1)
        for n, (low, high) in enumerate(lows_highs)
    ]
    with bars.writing(tmp_path / keeper.HOT) as round_:
        round_.five(line, held)
    made = {  # order: its price, minutes after nine it was filled
        "20261203-rsi2-UNDER": ("312", 4),
        "20261203-rsi2-OVER": ("351.5", 6),
        "20261203-rsi2-LOWEDGE": ("318", 11),
        "20261203-rsi2-HIGHEDGE": ("350", 1),
        "20261203-rsi2-NOTYET": ("999", 20),
    }
    fills = [
        Fill(name, name, line.symbol, 1, Decimal(price), day) for name, (price, _) in made.items()
    ]
    moments = {name: at + timedelta(minutes=after) for name, (_, after) in made.items()}
    monkeypatch.setattr(book, "fills", lambda _root: fills)
    monkeypatch.setattr(order_times, "first_fills", lambda _root: moments)
    assert cost_drift.main({"KESTREL2_DATA": str(tmp_path)}) == 0
    said = capsys.readouterr().out.strip().splitlines()
    named = [s for s in said if "never traded" in s]
    assert len(named) == 2, f"the two false prices are not each named once: {said}"
    under, over = named
    assert all(w in under for w in ("20261203-rsi2-UNDER", line.symbol, "312", "318", "350"))
    assert all(w in over for w in ("20261203-rsi2-OVER", line.symbol, "351.5", "318", "350"))
    (count,) = [s for s in said if s.startswith("fill prices:")]
    assert "4 checked" in count and "2 outside" in count and "1 waiting" in count, count
    assert said[-1].startswith("cost drift"), "the drift is no longer the last word"
    # never held or no store: it waits; a fill with no kept moment is not looked at
    fills[:] = [
        Fill(name, name, LINES[1].symbol, 1, Decimal(1), day)
        for name in ("20261203-rsi2-NOTYET", "20261203-rsi2-NOMOMENT")
    ]
    assert fill_range.told(tmp_path) == ["fill prices: 0 checked, 0 outside, 1 waiting"]
    (tmp_path / keeper.HOT).unlink()
    assert fill_range.told(tmp_path) == ["fill prices: 0 checked, 0 outside, 1 waiting"]
