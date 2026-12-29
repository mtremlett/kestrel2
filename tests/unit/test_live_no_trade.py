"""A line the broker has no data for in the minutes asked is no trade, not a missed bar."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from desk import keeper_live
from desk.lines import Line
from desk.spans import Timed

NOW = datetime(2026, 11, 16, 9, 10, tzinfo=UTC)
TRADING, QUIET, REFUSED = (Line(s, "LSE", "GBP", 1) for s in ("AAA", "BBB", "CCC"))
SAYS = {QUIET: "HMDS query returned no data", REFUSED: "Trading TWS session is elsewhere"}


def _ask(line: Line, now: datetime) -> tuple[Timed, ...]:
    if line in SAYS:
        raise ValueError(f"the gateway says 162: {SAYS[line]}")
    price = Decimal(250)
    return (Timed("1m", now - timedelta(minutes=1), price, price, price, price, 1),)


def test_a_quiet_line_the_broker_has_no_data_for_is_told_as_no_trade_not_missed(
    tmp_path: Path,
) -> None:
    hot = tmp_path / "some" / "hot.db"
    hot.parent.mkdir()
    (hot.parent / keeper_live.OWED_MINUTES).write_text('["BBB", "CCC"]')  # all three asked at once
    words, missed = keeper_live.minute_round(hot, (TRADING, QUIET, REFUSED), NOW, _ask)
    assert [m.split(":")[0] for m in missed] == ["CCC"]
    assert "no trade: BBB" in words
    assert "BBB" not in (hot.parent / keeper_live.OWED_MINUTES).read_text()
    _, alone = keeper_live.minute_round(tmp_path / "alone" / "hot.db", (QUIET,), NOW, _ask)
    assert [m.split(":")[0] for m in alone] == ["BBB"]
