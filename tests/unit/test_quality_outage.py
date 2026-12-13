"""A venue's feed outage: the five-minute bars it left out of the last session are pulled."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from desk import bars, quality
from desk.lines import LINES
from desk.spans import Five


def test_five_minute_bars_missing_from_a_venues_last_session_are_pulled_from_the_broker_and_written(
    tmp_path: Path,
) -> None:
    isf, sgln = (next(ln for ln in LINES if ln.symbol == s) for s in ("ISF", "SGLN"))
    price, path = Decimal(10), tmp_path / bars.LIVE
    now, opened = datetime(2026, 11, 27, 21, tzinfo=UTC), datetime(2026, 11, 27, 8, tzinfo=UTC)
    day = [opened + timedelta(minutes=5 * n) for n in range(102)]
    with bars.writing(path, bars.Source.IBKR) as round_:
        for line, starts in {isf: day[:94], sgln: day[13:94]}.items():
            round_.five(line, [Five(t, price, price, price, price, 5) for t in starts])
    assert "bars missing in its venue's feed" in str(quality.cell(path, isf, "5m", now))

    def pull(_line: object, span: str) -> list[Five]:
        return [Five(t, price, price, price, price, 5) for t in day[94:]] if span == "5m" else []

    wrote = quality.fill_cells(path, [isf], ((bars.Source.IBKR, pull),), now)
    assert wrote == [f"ISF/5m: {bars.Source.IBKR.value}"]
    assert quality.cell(path, isf, "5m", now) is None
