"""running_reviews - a trade closed today asks for the next day's bars only once its own market
has shut and its closes are due, so the price door notes no trouble before then."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from test_running import MON, _desk

from desk import book, command_parts, gateway, running
from desk.broker import Fill
from desk.running_notes import Saved, notes


def test_running_reviews_ask_for_the_next_days_bars_only_after_the_lines_market_has_shut(
    tmp_path: Path,
) -> None:
    """IITU bought Friday and sold on Monday morning, through the desk's real price door over a
    store no venue of which is readied for Tuesday yet."""
    root, today = tmp_path / "desk", MON.date()
    asked = list[date]()
    desk, _ = _desk(root)

    def door(day: date) -> Saved:
        asked.append(day)
        return command_parts.venues_apart(root, tmp_path, lambda: MON, day)

    desk, friday = replace(desk, held=door), today - timedelta(days=3)
    for day in (friday, today):
        book.record_rates(root, day, {"GBP": Decimal(1)})
    buy = Fill("b.01", f"{friday:%Y%m%d}-rsi2-IITU", "IITU", 26, Decimal("37.55"), friday)
    sale = Fill("s.01", f"{today:%Y%m%d}-rsi2-IITU-sale", "IITU", -26, Decimal("38.40"), today)
    book._record(root, [buy, sale])
    ready, after = gateway.Known(gateway.State.READY, "ready"), today + timedelta(days=1)
    running._say(desk, MON.replace(hour=10), ready)
    early = [(n.what, n.words) for n in notes(root) if n.at.date() > today]
    assert not early, f"trouble noted for a day whose bars are not due yet: {early}"
    assert after not in asked, "asked for the next day's bars with London open"
    running._say(desk, MON.replace(hour=19), ready)
    assert after in asked, "never asked once London had shut"
