"""The quality monitor's verdict on one cell: a weekly bar's age."""

from datetime import UTC, date, datetime, time
from decimal import Decimal
from pathlib import Path

from desk import bars, quality
from desk.lines import LINES
from desk.spans import Timed

SPY = next(line for line in LINES if line.symbol == "SPY")
TODAY = date(2026, 11, 17)
NOW = datetime.combine(TODAY, time(), UTC)
P = Decimal(600)


def test_a_weekly_bar_is_fresh_for_the_last_complete_week_and_stale_after_a_fortnight(
    tmp_path: Path,
) -> None:
    mondays = (date(2026, 11, 2), date(2026, 11, 9), date(2026, 11, 16))
    for monday, why in zip(
        mondays, ("newest 2026-11-02, last session 2026-11-09", None, None), strict=True
    ):
        path = tmp_path / str(monday) / bars.LIVE
        at = datetime.combine(monday, time(), UTC)
        with bars.writing(path, bars.Source.IBKR) as held:
            held.timed(SPY, "1wk", [Timed("1wk", at, P, P, P, P, 5)])
        assert quality.cell(path, SPY, "1wk", NOW) == why
