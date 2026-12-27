"""The research bars in the history database: what grid/store holds is
read back from it bar for bar, each under its source, and a second import adds nothing."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars, venues
from desk.bars import Source
from desk.lines import POUND, Line
from desk.store import Bar
from lab import bills, shiller, universe, universe_history, universe_parts

END = date(2026, 11, 2)
US, LSE = Line("AAPL", "US", "USD", 1), Line("ISF", "LSE", "GBP", 1)
DAYS = {
    line: venues.sessions(line.venue, date(2026, 10, 19), date(2026, 10, 30)) for line in (US, LSE)
}


def _bars(line: Line) -> tuple[Bar, ...]:
    return tuple(
        Bar(d, Decimal(10 + n), Decimal(12 + n), Decimal(9 + n), Decimal(11 + n), 100 + n)
        for n, d in enumerate(DAYS[line])
    )


def test_a_missing_session_is_named_and_a_complete_line_is_not(tmp_path: Path) -> None:
    path = tmp_path / bars.LIVE
    with bars.writing(path, Source.ARCHIVE) as opened:  # ISF lacks its fifth session
        opened.days(LSE, [b for b in _bars(LSE) if b.day != DAYS[LSE][4]])
        opened.days(US, _bars(US))
    first = universe_history.run(path, universe.YARDSTICKS, END)
    assert f"research history; ISF has no bar on {DAYS[LSE][4]}" in first
    assert universe_history.missing(path, LSE, DAYS[LSE][-1] + timedelta(1)) == (DAYS[LSE][4],)
    assert universe_history.run(path, [US], END) == "research history"


def test_the_pounds_noon_rates_fill_only_the_days_before_the_archives_first(tmp_path: Path) -> None:
    path, one = tmp_path / bars.LIVE, Decimal("1.30")
    with bars.writing(path, Source.ARCHIVE) as opened:
        opened.days(POUND, [Bar(DAYS[US][2], one, one, one, one, 0)])
    given = f"observation_date,DEXUSUK\n{DAYS[US][0]},1.50\n{DAYS[US][1]},\n{DAYS[US][2]},1.99\n"
    assert universe_history.enter_noon(path, given) == 1  # the blank day and the held day: none
    assert universe_history.enter_noon(path, given) == 0
    assert [(b.day, b.close) for b in bars.daily(path, POUND)] == [
        (DAYS[US][0], Decimal("1.50")),
        (DAYS[US][2], Decimal("1.30")),
    ]
    assert bars.sources(path, POUND, bars.DAILY) == {Source.FED_NOON: 1, Source.ARCHIVE: 1}


def test_research_reads_the_database_and_names_a_line_it_lacks(tmp_path: Path) -> None:
    path = tmp_path / bars.LIVE
    with bars.writing(path, Source.ARCHIVE) as opened:
        opened.days(US, _bars(US))
    assert universe_parts.read(path, US).bars == _bars(US)
    with pytest.raises(FileNotFoundError, match="ISF on LSE"):
        universe_parts.read(path, LSE)


def test_the_month_tables_enter_through_the_one_command_table_with_no_wrapper_each(
    tmp_path: Path,
) -> None:
    for gone in ("enter_shiller", "enter_month_end", "enter_month_end_price"):
        assert not hasattr(universe_history, gone)
    rows = [f"1901-{m:02d}-01,6.10,0.24,0.5" for m in (1, 2, 3)]
    given = tmp_path / "shiller.csv"
    given.write_text("\n".join(["Date,SP500,Dividend,Earnings", *rows]), encoding="utf-8")
    path = tmp_path / bars.LIVE
    assert "3 months added, 3 held" in universe_history.main(["shiller", str(given)], tmp_path)
    assert "0 months added, 3 held" in universe_history.main(["shiller", str(given)], tmp_path)
    held = bars.daily(path, shiller.LINE)
    assert [b.day for b in held] == [date(1901, m, 1) for m in (1, 2, 3)]
    assert held[0].close == Decimal("6.1000") and held[1].close == Decimal("6.1200")
    assert bars.sources(path, shiller.LINE, bars.DAILY) == {Source.SHILLER: 3}


def test_the_short_rate_line_enters_from_1901_and_a_gap_is_refused(tmp_path: Path) -> None:
    path = tmp_path / bars.LIVE
    rows = [f"1901-{m:02d}-01,3.5,commercial paper" for m in (1, 2, 3)]
    table = "\n".join(["Date,Rate,Source", *rows])
    assert universe_history.enter_bills(path, table) == 3
    assert universe_history.enter_bills(path, table) == 0
    held = bars.daily(path, bills.RATE_LINE)
    assert [b.day for b in held] == [date(1901, m, 1) for m in (1, 2, 3)]
    assert held[0].close == Decimal("3.5")
    assert bars.sources(path, bills.RATE_LINE, bars.DAILY) == {Source.BILLS: 3}
    with pytest.raises(ValueError, match="1901-04-01"):
        universe_history.enter_bills(path, table.replace("1901-03-01", "1901-04-01"))


def test_the_command_puts_the_line_from_january_1901_in_the_store(tmp_path: Path) -> None:
    given = tmp_path / "shiller.csv"
    rows = [f"{y}-{m:02d}-01,6.10,0.24" for y, m in ((1900, 12), (1901, 1), (1901, 2))]
    given.write_text("\n".join(["Date,SP500,Dividend", *rows]), encoding="utf-8")
    said = universe_history.main(["shiller", str(given)], tmp_path)
    assert said == "SPXTR: 2 months added, 2 held, 1901-01-01 to 1901-02-01"
    assert bars.daily(tmp_path / bars.LIVE, shiller.LINE)[0].day == date(1901, 1, 1)
    again = universe_history.main(["shiller", str(given)], tmp_path)
    assert again == "SPXTR: 0 months added, 2 held, 1901-01-01 to 1901-02-01"
    with pytest.raises(ValueError, match="shiller <table.csv>"):
        universe_history.main(["noon"], tmp_path)


def test_the_bills_command_puts_the_rate_line_from_january_1901_in_the_store(
    tmp_path: Path,
) -> None:
    given = tmp_path / "bills.csv"
    rows = [f"1901-{m:02d}-01,3.5,commercial paper" for m in (1, 2)]
    given.write_text(chr(10).join(["Date,Rate,Source", *rows]), encoding="utf-8")
    said = universe_history.main(["bills", str(given)], tmp_path)
    assert said == f"{bills.RATE_LINE.symbol}: 2 months added, 2 held, 1901-01-01 to 1901-02-01"
    again = universe_history.main(["bills", str(given)], tmp_path)
    assert again == f"{bills.RATE_LINE.symbol}: 0 months added, 2 held, 1901-01-01 to 1901-02-01"


def test_the_index_command_puts_the_sp500_from_1983_in_the_store(tmp_path: Path) -> None:
    days = [date(1983, 1, n) for n in range(3, 8)]
    rows = [f"{d},{140 + n}.5" for n, d in enumerate(days)]
    given = tmp_path / "index.csv"
    given.write_text(chr(10).join(["Date,Close", *rows]), encoding="utf-8")
    said = universe_history.main(["index", str(given)], tmp_path)
    assert said == "SPX: 5 days added, 5 held, 1983-01-03 to 1983-01-07"
    held = bars.daily(tmp_path / bars.LIVE, universe_history.SPX_LINE)
    assert held[0].day == date(1983, 1, 3) and held[0].close == Decimal("140.5")
    assert bars.sources(tmp_path / bars.LIVE, universe_history.SPX_LINE, bars.DAILY) == {
        Source.ARCHIVE: 5
    }
    assert universe_history.main(["index", str(given)], tmp_path).startswith("SPX: 0 days")
    given.write_text(chr(10).join(["Date,Close", *rows[:2], *rows[3:]]), encoding="utf-8")
    with pytest.raises(ValueError, match=str(days[2])):
        universe_history.main(["index", str(given)], tmp_path / "other")
    for bad in ("1983-01-04,nan", "1983-01-04,0"):
        given.write_text(chr(10).join(["Date,Close", rows[0], bad, *rows[2:]]), encoding="utf-8")
        with pytest.raises(ValueError, match="1983-01-04 is"):
            universe_history.main(["index", str(given)], tmp_path / "bad")
    given.write_text(chr(10).join(["Date,Open,Close", *rows]), encoding="utf-8")
    with pytest.raises(ValueError, match="header"):
        universe_history.main(["index", str(given)], tmp_path / "bad")
    for extra in ("1983-01-04,6", "1983-01-08,5"):
        given.write_text(chr(10).join(["Date,Close", *rows, extra]), encoding="utf-8")
        with pytest.raises(
            ValueError, match="twice" if extra.endswith("6") else "differ on 1983-01-08"
        ):
            universe_history.main(["index", str(given)], tmp_path / "bad")


def test_the_index_reads_its_us_sessions_from_the_one_calendar(tmp_path: Path) -> None:
    assert not hasattr(universe_history, "_us_sessions") and not hasattr(universe_history, "GLORIA")
    first, last = date(1985, 9, 24), date(1985, 9, 30)
    days = venues.sessions("US", first, last)
    assert date(1985, 9, 27) not in days and len(days) == 4
    given = tmp_path / "index.csv"
    rows = [f"{d},100" for d in days]
    given.write_text(chr(10).join(["Date,Close", *rows]), encoding="utf-8")
    assert universe_history.main(["index", str(given)], tmp_path).startswith("SPX: 4 days")
    rows.insert(2, "1985-09-27,100")
    given.write_text(chr(10).join(["Date,Close", *rows]), encoding="utf-8")
    with pytest.raises(ValueError, match="differ on 1985-09-27"):
        universe_history.main(["index", str(given)], tmp_path / "other")


def test_the_month_end_command_puts_its_line_from_january_1901_in_the_store(
    tmp_path: Path,
) -> None:
    given = tmp_path / "welch_goyal.csv"
    rows = [f"{ym},6.10,0.24" for ym in (190012, 190101, 190102)]
    given.write_text(chr(10).join(["yyyymm,Index,D12", *rows]), encoding="utf-8")
    said = universe_history.main(["monthend", str(given)], tmp_path)
    symbol = shiller.MONTH_END_LINE.symbol
    assert said == f"{symbol}: 2 months added, 2 held, 1901-01-01 to 1901-02-01"
    held = bars.daily(tmp_path / bars.LIVE, shiller.MONTH_END_LINE)
    assert held[1].close == Decimal("6.1200")
    assert bars.sources(tmp_path / bars.LIVE, shiller.MONTH_END_LINE, bars.DAILY) == {
        Source.ARCHIVE: 2
    }
    again = universe_history.main(["monthend", str(given)], tmp_path)
    assert again == f"{symbol}: 0 months added, 2 held, 1901-01-01 to 1901-02-01"


def test_the_month_end_price_command_puts_the_index_alone_in_the_store(tmp_path: Path) -> None:
    given = tmp_path / "welch_goyal.csv"
    rows = [f"{ym},6.10,0.24" for ym in (190012, 190101, 190102)]
    given.write_text(chr(10).join(["yyyymm,Index,D12", *rows]), encoding="utf-8")
    said = universe_history.main(["monthprice", str(given)], tmp_path)
    symbol = shiller.MONTH_END_PRICE_LINE.symbol
    assert said == f"{symbol}: 2 months added, 2 held, 1901-01-01 to 1901-02-01"
    held = bars.daily(tmp_path / bars.LIVE, shiller.MONTH_END_PRICE_LINE)
    assert [b.close for b in held] == [Decimal("6.1000"), Decimal("6.1000")]


def test_a_london_research_lines_close_in_another_unit_is_named_by_line_and_day(
    tmp_path: Path,
) -> None:
    """Root-blocker row 453: seven XMWX closes were dollars labelled pounds and the history
    check said nothing; every London line the board judges is read, its unit faults named."""
    pick = {line.symbol: line for line in universe.BROADS}
    days = venues.sessions("LSE", date(2026, 10, 19), date(2026, 10, 30))
    rate = Decimal("1.30")

    def priced(odd: date | None, scale: Decimal) -> list[Bar]:
        out = []
        for n, d in enumerate(days):
            k = scale if d == odd else Decimal(1)
            out.append(Bar(d, (10 + n) * k, (12 + n) * k, (9 + n) * k, (11 + n) * k, 100 + n))
        return out

    path = tmp_path / bars.LIVE
    with bars.writing(path, Source.ARCHIVE) as opened:
        opened.days(POUND, [Bar(d, rate, rate, rate, rate, 0) for d in days])
        opened.days(pick["XMWX"], priced(days[3], rate))  # a dollar close among pounds
        opened.days(pick["SGLN"], priced(days[6], Decimal(100)))  # pence: refused at the write
        opened.days(pick["IWDP"], priced(None, Decimal(1)))  # whole
    said = universe.import_history(tmp_path, date(2026, 11, 2))
    assert "XMWX" in said and str(days[3]) in said, said
    held = {bar.day for bar in bars.daily(path, pick["SGLN"])}
    assert days[6] not in held and len(held) == len(days) - 1 and "SGLN" not in said, said
    assert "IWDP" not in said, said
