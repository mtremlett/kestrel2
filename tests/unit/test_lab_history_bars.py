"""The ladder's bars come from the history database alone: its lines, each line's bars and the
pound are read there with no grid/store folder, and a line it lacks is named."""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars
from desk.lines import ADJUSTED, POUND, REFERENCE
from desk.spans import Five, Timed
from desk.store import Bar
from lab import history_bars, ladder, market, universe

ONE, TWO = universe.UNIVERSE[0], universe.UNIVERSE[1]
DAYS = [ladder.END - timedelta(n) for n in range(10, -3, -1)]  #: two days run past the window


def _series(price: str) -> list[Bar]:
    close = Decimal(price)
    return [Bar(d, close, close, close, close, 0) for d in DAYS]


def test_each_set_reads_lines_bars_and_pound_from_the_history_database_and_names_a_lack(
    tmp_path: Path,
) -> None:
    with pytest.raises(FileNotFoundError, match=bars.HISTORY):
        history_bars.lines(tmp_path)
    with bars.writing(tmp_path / bars.LIVE) as opened:
        opened.days(ONE, _series("10"))
    assert not (tmp_path / "grid").exists()
    assert history_bars.lines(tmp_path) == (ONE,)
    read = history_bars.reader(tmp_path)
    assert [b.day for b in read(ONE)] == [d for d in DAYS if d <= ladder.END]
    #: a line the database lacks is its cell's failure (`ladder.FAILED`), said at the door, so no
    #: caller of the reader (a set, the chain, Monte Carlo) is stopped by one such line
    with pytest.raises(ladder.FAILED, match=TWO.symbol):
        read(TWO)
    with pytest.raises(LookupError, match=POUND.symbol):
        history_bars.pounds(tmp_path)
    #: a day the archive lacks, filled by the one writer from FRED's DEXUSUK, is the rate read
    held, fed = _series("1.25"), _series("1.6")[5:6]
    for source, given in (bars.Source.ARCHIVE, held[:5] + held[6:]), (bars.Source.FED_NOON, fed):
        with bars.writing(tmp_path / bars.LIVE, source) as opened:
            opened.days(POUND, given)
    rates = history_bars.pounds(tmp_path)
    assert rates[DAYS[6]] == Decimal("0.625") and rates[DAYS[5]] == Decimal("0.8")
    assert rates[ladder.END] == Decimal("0.8") and min(rates) > DAYS[0]
    assert max(rates) == ladder.END and isinstance(next(iter(rates)), date)


def test_the_daily_reader_serves_total_return_bars(tmp_path: Path) -> None:
    """The ladder judges on total return (UNI-07): a reference line's daily bars are its
    dividend-adjusted twin, so the dividend day's close carries the payout; other lines as held."""
    ref, twin, paid = REFERENCE[0], ADJUSTED[0], DAYS[5]
    assert ref in universe.UNIVERSE
    traded = [Bar(d, *(Decimal(100 if d < paid else 98),) * 4, 0) for d in DAYS]
    with bars.writing(tmp_path / bars.LIVE) as opened:
        opened.days(ref, traded)
        opened.days(twin, _series("98"))  #: the archive scales the days before the payout
        opened.days(ONE, _series("10"))
    read = history_bars.reader(tmp_path)
    assert [b.close for b in read(ref)] == [Decimal(98)] * 11
    assert list(read(ONE)) == _series("10")[:11]


def test_every_research_lines_old_holes_are_listed_by_the_preflights_own_rule(
    tmp_path: Path,
) -> None:
    """R-RUNGS-40: a session missing deep in a research line's daily history is listed for the
    greenkeeper, by the same rule the ladder's pre-flight refuses a set on; a whole line is not."""
    with pytest.raises(FileNotFoundError, match=bars.HISTORY):
        history_bars.holes(tmp_path)
    old = [date(2001, 7, d) for d in (23, 24, 25, 26, 27, 30)]
    lost = old[3]
    with bars.writing(tmp_path / bars.LIVE) as opened:
        opened.days(ONE, [Bar(d, *(Decimal(5),) * 4, 0) for d in old if d != lost])
        opened.days(TWO, _series("20"))
    assert history_bars.holes(tmp_path) == {ONE: (lost,)}
    named = market.gaps(ONE, bars.daily(history_bars.database(tmp_path), ONE), *old[::5])
    assert named == (f"{ONE.symbol} has no bar on {lost}, a session of {ONE.venue}",)


def test_a_reader_serves_each_span_and_names_one_it_lacks(tmp_path: Path) -> None:
    """Bars of any span come through the one door, each read back as written up to the window's
    end, point in time: a bar not finished by the end of `ladder.END` is never served; a span
    the store lacks for a line, or one it never holds, is named."""
    night = datetime.combine(ladder.END + timedelta(1), time(), UTC)
    hours = [night - timedelta(hours=n) for n in (3, 1, -1)]  #: the last runs past the window
    weeks = [datetime(2026, 11, d, tzinfo=UTC) for d in (2, 9)]  #: the 9th's week ends past it
    fives = [night - timedelta(minutes=n) for n in (10, 5, -5)]
    written = {
        "1h": [Timed("1h", s, *(Decimal(7),) * 4, 1) for s in hours],
        "1wk": [Timed("1wk", s, *(Decimal(8),) * 4, 2) for s in weeks],
    }
    five = [Five(s, *(Decimal(9),) * 4, 3) for s in fives]
    with bars.writing(tmp_path / bars.LIVE) as opened:
        for span, timed in written.items():
            opened.timed(ONE, span, timed)
        opened.five(ONE, five)
    assert list(history_bars.reader(tmp_path, "1h")(ONE)) == written["1h"][:2]
    assert list(history_bars.reader(tmp_path, "1wk")(ONE)) == written["1wk"][:1]
    assert list(history_bars.reader(tmp_path, bars.FIVE)(ONE)) == five[:2]
    with pytest.raises(ladder.FAILED, match=f"4h bars for {ONE.symbol}"):
        history_bars.reader(tmp_path, "4h")(ONE)


@pytest.mark.parametrize("span", ["1m", "2m", "3h"])
def test_a_span_under_five_minutes_is_refused_by_the_ladders_reader(span: str) -> None:
    """B3, LAD-13: the reader reads 5m to 1wk; a shorter span, or one no store holds, is refused
    at the door naming it and the spans it reads, never a cell's fault later."""
    with pytest.raises(ValueError, match=f"'{span}' is no span the ladder reads: one of five-"):
        history_bars.reader(Path("unread"), span)
