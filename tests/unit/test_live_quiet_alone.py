"""A quiet line asked by itself is no trade while its market's other lines still send minutes."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from desk import keeper_live
from desk.lines import Line
from desk.spans import Timed

NOW = datetime(2026, 11, 16, 15, 10, tzinfo=UTC)  # London and New York both open
TRADING, QUIET = (Line(s, "LSE", "GBP", 1) for s in ("AAA", "BBB"))
ABROAD = Line("CCC", "US", "USD", 1)


def _ask(line: Line, now: datetime) -> tuple[Timed, ...]:
    if line != TRADING:
        raise ValueError("the gateway says 162: HMDS query returned no data")
    price = Decimal(250)
    return (Timed("1m", now - timedelta(minutes=1), price, price, price, price, 1),)


def test_a_quiet_line_asked_alone_is_no_trade_while_its_market_still_sends_prices(
    tmp_path: Path,
) -> None:
    hot = tmp_path / "some" / "hot.db"
    keeper_live.minute_round(hot, (TRADING,), NOW, _ask)
    words, missed = keeper_live.minute_round(hot, (QUIET,), NOW + timedelta(minutes=1), _ask)
    assert missed == []
    assert "no trade: BBB" in words
    assert "BBB" not in (hot.parent / keeper_live.OWED_MINUTES).read_text()
    _, abroad = keeper_live.minute_round(hot, (ABROAD,), NOW + timedelta(minutes=1), _ask)
    assert [m.split(":")[0] for m in abroad] == ["CCC"]  # London's prices say nothing of New York
    _, later = keeper_live.minute_round(hot, (QUIET,), NOW + timedelta(hours=1), _ask)
    assert [m.split(":")[0] for m in later] == ["BBB"]
