"""One command names each false opening price with dividends in."""

from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

from desk import audit, bars, lines
from desk.store import Bar
from lab import universe_history


def _bar(day: int, opened: str, close: str) -> Bar:
    first, last = Decimal(opened), Decimal(close)
    low, high = min(first, last) - 1, max(first, last) + 1
    return Bar(date(2026, 11, day), first, high, low, last, 1000)


def test_the_command_names_each_false_opening_price_with_dividends_in(tmp_path: Path) -> None:
    """A false open is named by its date; a day it cannot judge is never passed as sound."""
    path = tmp_path / bars.LIVE
    plain = audit.line_of("US", "SH")
    twin = replace(plain, symbol="SH" + lines.TAG, adjusted=True)
    assert "could not tell" in universe_history.main(["opens", "SH"], tmp_path)
    with bars.writing(path, bars.Source.ARCHIVE) as held:
        held.days(plain, [_bar(13, "40", "40.4"), _bar(16, "40.5", "40.2")])
        held.days(twin, [_bar(13, "36", "36.36"), _bar(16, "38.5", "36.18")])
    said = universe_history.main(["opens", "SH"], tmp_path)
    assert "2026-11-16" in said
    assert "2026-11-13" not in said
    with bars.writing(path, bars.Source.ARCHIVE) as held:
        held.days(twin, [_bar(16, "36.45", "36.18")])
    assert "no false opening price" in universe_history.main(["opens", "SH"], tmp_path)
    with bars.writing(path, bars.Source.ARCHIVE) as held:
        held.days(twin, [_bar(17, "36", "36")])
    said = universe_history.main(["opens", "SH"], tmp_path)
    assert "could not tell on 2026-11-17" in said and "no false opening price" not in said
    with bars.writing(path, bars.Source.ARCHIVE) as held:
        held.days(plain, [_bar(18, "50", "36")])
        outside = Bar(date(2026, 11, 18), Decimal(50), Decimal(37), Decimal(35), Decimal(36), 1000)
        held.days(twin, [outside])
    assert "false opening price on 2026-11-18" in universe_history.main(["opens", "SH"], tmp_path)
