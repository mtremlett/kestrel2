"""A fill whose moment was not kept, a stop's sale most of all, is checked against its day."""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars, book, keeper, order_times
from desk.broker import Fill
from desk.lines import LINES
from desk.spans import Five
from lab import cost_drift


def test_a_fill_with_no_kept_moment_is_checked_against_its_whole_day_or_waits(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The line trades from 318 to 350 on the 3rd and again on the 4th, its last saved day."""
    line, at = LINES[0], datetime(2026, 12, 3, 9, 0, tzinfo=UTC)
    (tmp_path / "desk").mkdir()
    low, high = Decimal(318), Decimal(350)
    with bars.writing(tmp_path / keeper.HOT) as round_:
        round_.five(line, [Five(at + timedelta(days=n), low, high, low, high, 1) for n in (0, 1)])
    made = (  # its order, its price, the day it is booked for
        ("20261202-rsi2-UNDER-stop", "312", date(2026, 12, 3)),
        ("20261202-rsi2-INSIDE-stop", "318", date(2026, 12, 3)),
        ("20261202-rsi2-LASTDAY-stop", "312", date(2026, 12, 4)),
        ("20261202-rsi2-UNSAVED-stop", "312", date(2026, 12, 2)),
    )
    fills = [Fill(name, name, line.symbol, -1, Decimal(price), day) for name, price, day in made]
    monkeypatch.setattr(book, "fills", lambda _root: fills)
    monkeypatch.setattr(order_times, "first_fills", lambda _root: {})
    assert cost_drift.main({"KESTREL2_DATA": str(tmp_path)}) == 0
    said = capsys.readouterr().out.strip().splitlines()
    (count,) = [s for s in said if s.startswith("fill prices:")]
    assert count == "fill prices: 2 checked, 1 outside, 2 waiting", count
    (named,) = [s for s in said if "never traded" in s]
    assert all(w in named for w in ("20261202-rsi2-UNDER-stop", "312", "318", "350")), named
