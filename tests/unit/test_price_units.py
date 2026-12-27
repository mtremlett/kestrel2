"""One table of every price source the desk hears (RB-362): each by a line the broker prices in
pence, one it prices in pounds and one in dollars, each price reaching the desk in the line's
currency. A module that hears from outside and is in neither list here is red."""

from __future__ import annotations

import json
import re
import sqlite3
from collections.abc import Callable
from contextlib import closing
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import archive, bars, collector, history, keeper_live, listing, live, paper, reports
from desk.bars import Five
from desk.lines import LINES, POLLED_LINES, POUND, Line
from desk.store import Bar
from desk.t212_track import fills as his_fills

ROOT = Path(__file__).resolve().parents[2]
BY = {line.symbol: line for line in LINES}
PENCE, POUNDS, DOLLARS = BY["SGLN"], BY["VUAG"], BY["AAPL"]
#: each line: the broker's unit for it, a price as a source tells it, and that price in its currency
TOLD = {
    PENCE: (100, "5534", Decimal("55.34")),
    POUNDS: (1, "110.68", Decimal("110.68")),
    DOLLARS: (1, "190.5", Decimal("190.5")),
}
CENT = ((Decimal(0), Decimal("0.01")),)
LISTED: dict[str, listing.Listing | listing.Unlisted] = {
    line.symbol: listing.Listing(
        line, str(n), "LSEETF" if line.venue == "LSE" else "NASDAQ", TOLD[line][0], CENT
    )
    for n, line in enumerate(TOLD, 1)
}
NOON = datetime(2026, 12, 8, 15, 0, tzinfo=UTC)  #: a Tuesday, both venues open
Hear = Callable[[Path, Line, str], Decimal | None]


def _bar(price: str) -> Bar:
    return Bar(NOON.date(), *(Decimal(price),) * 4, 1000)


def _keep_listings(root: Path, day: date) -> Path:
    """The desk's kept listing of a day, every polled line in it, as its own round leaves it."""
    path = root / "desk" / listing.KEPT / f"{day}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = {
        line.symbol: {
            "contract": str(n),
            "exchange": "LSEETF" if line.venue == "LSE" else "NASDAQ",
            "magnifier": TOLD[line][0] if line in TOLD else 1,
            "steps": [["0", "0.01"]],
        }
        for n, line in enumerate(POLLED_LINES, 1)
    }
    path.write_text(json.dumps(rows), encoding="utf-8")
    return path


def _body(source: str, line: Line, told: str, day: date) -> bytes:
    """The vendor's own answer: a London close, or a day of every line for the grouped one."""
    return {
        "massive": f'{{"results": [{{"T": "{line.symbol}", "c": {told}}}]}}',
        "tiingo": f'[{{"date": "{day}T00:00:00.000Z", "close": {told}}}]',
        "eodhd": f'[{{"date": "{day}", "close": {told}}}]',
        "alphavantage": f'{{"Time Series (Daily)": {{"{day}": {{"4. close": "{told}"}}}}}}',
    }[source].encode()


def _collect(root: Path, source: str, line: Line, told: str) -> tuple[date, int]:
    """One day's collection of one source, on the first day that is the line's turn (a source
    never asked for the line is run on the last day tried): the day and the exit code."""
    one = next(s for s in collector.SOURCES if s.name == source)
    for n in range(3 * len(LINES)):
        now = datetime(2026, 9, 1, 22, tzinfo=UTC) + timedelta(days=n)
        day = collector._ended(one.venue, now)[0]
        subjects = {subject for subject, _ in one.asks("k", day)}
        if subjects & {line.symbol, "grouped"}:
            break

    def ask(address: str) -> bytes:
        if "EARNINGS" in address:
            return b"symbol,name,reportDate\n"
        mine = line.symbol in address or "grouped" in address
        return _body(source, line, told, day) if mine else b"[]"

    return day, collector.run(root, {f"{one.key}_API_KEY": "k"}, now, ask)


def _collected(source: str) -> Hear:
    def hear(root: Path, line: Line, told: str) -> Decimal | None:
        _keep_listings(root, date(2026, 8, 31))
        day, code = _collect(root, source, line, told)
        priced, refused = collector.prices(root, day)
        assert code == 0 and not refused
        assert [p.told for p in priced if p.subject == line.symbol] in ([told], [])
        return next((p.close for p in priced if p.subject == line.symbol), None)

    return hear


def _yahoo(_: Path, line: Line, told: str) -> Decimal:
    stamp = int(NOON.timestamp())
    says = {PENCE: "GBp", POUNDS: "GBP", DOLLARS: "USD"}[line]
    ends = f'"currentTradingPeriod": {{"regular": {{"end": {stamp}}}}}'
    meta = f'"symbol": "{archive._name(line)}", "currency": "{says}", "dataGranularity": "1d"'
    quote = ", ".join(f'"{k}": [{told}]' for k in ("open", "high", "low", "close"))
    body = (
        f'{{"chart": {{"error": null, "result": [{{"meta": {{{meta}, "regularMarketTime": {stamp},'
        f' {ends}}}, "timestamp": [{stamp}], "indicators": {{"quote": [{{{quote},'
        f' "volume": [5]}}]}}}}]}}}}'
    )
    return archive.parse(line, body.encode())[0].close


def _history(root: Path, line: Line, told: str) -> Decimal:
    _keep_listings(root, NOON.date())
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(paper, "dial", None)  # the day's kept listing answers: nothing is dialled
        door = paper.Door(history.CLIENT)
        got = history.priced(root / "desk", NOON, {line: [_bar(told)]}, door)[line]
    assert isinstance(got, list)
    first: Bar = got[0]
    return first.close


def _live(root: Path, line: Line, told: str) -> Decimal:
    five, forming = (Five(at, *(Decimal(told),) * 4, 5) for at in (NOON - live.BAR, NOON))
    ask = live.ibkr(root, lambda _s: None, lambda *_: (five, forming), lambda *_, **__: LISTED)
    bar: Five = ask(line, NOON)[0]
    return bar.close


def _trades(_: Path, line: Line, told: str) -> Decimal:
    one = LISTED[line.symbol]
    assert isinstance(one, listing.Listing)
    tape = keeper_live.Tape({line: one})
    moment = int(NOON.timestamp() * 1000)
    tape.take([paper.TICK_STRING, "6", "1", paper.RT_VOLUME, f"{told};5;{moment};5;{told};true"])
    return tape.since(line, NOON - live.BAR)[0][1]


def _fill(_: Path, line: Line, told: str) -> Decimal:
    one = LISTED[line.symbol]
    assert isinstance(one, listing.Listing)
    door, ref = paper.Door(paper.DESK), f"20261208-rsi2-{line.symbol}"
    made, clock = datetime(2026, 12, 8, 15), reports.CLOCKS[line.venue]
    told_as = (one.contract, line.symbol, Decimal(5), Decimal(told), made, clock)
    given = reports.Execution("1.01", str(paper.DESK), ref, "DU0000001", *told_as)
    return reports.fills((given,), LISTED, door).ours[0].price


def _his_export(_: Path, line: Line, told: str) -> Decimal | None:
    unit = {PENCE: "GBX", POUNDS: "GBP", DOLLARS: "USD"}[line]
    head = "Action,Time (UTC),ISIN,Ticker,ID,No. of shares,Price / share,Currency (Price / share)"
    row = f"Market buy,2026-12-08 15:00:00,{line.isin},{line.symbol},1,5,{told},{unit}"
    export = iter([f"{head}\n", f"{row}\n"])
    if unit == "USD":  # his account is read in pounds alone
        with pytest.raises(ValueError, match="a price in 'USD' is not read"):
            his_fills(export)
        return None
    return his_fills(export)[0].price


#: THE TABLE: each source, how the desk hears a price of it, and the venues it prices.
SOURCES: dict[str, tuple[Hear, set[str]]] = {
    "massive": (_collected("massive"), {"US"}),
    "tiingo": (_collected("tiingo"), {"US"}),
    "eodhd": (_collected("eodhd"), {"LSE"}),
    "alphavantage": (_collected("alphavantage"), {"LSE"}),
    "the free archive": (_yahoo, {"LSE", "US"}),
    "the broker's history": (_history, {"LSE", "US"}),
    "the broker's live bars": (_live, {"LSE", "US"}),
    "the broker's trades": (_trades, {"LSE", "US"}),
    "the broker's fills": (_fill, {"LSE", "US"}),
    "his Trading 212": (_his_export, {"LSE"}),
}
#: Each module that asks anything outside the desk, and the sources of the table it hears.
HEARS = {
    "desk/archive.py": {"the free archive"},
    "desk/collector.py": {s.name for s in collector.SOURCES if s.kind == collector.PRICE},
    "desk/history.py": {"the broker's history"},
    "desk/keeper_live.py": {"the broker's trades"},
    "desk/paper.py": {"the broker's live bars"},
    "desk/reports.py": {"the broker's fills"},
    "desk/t212.py": {"his Trading 212"},
}
#: The others that ask outside, and why no line's price comes in by them.
NO_PRICE = {
    "desk/backfill.py": "the Fed's rate of the pound",
    "desk/ended.py": "ended orders",
    "desk/listing.py": "the unit itself",
    "desk/messenger.py": "his phone",
    "lab/members_feed.py": "who is on a list",
    "lab/universe_history.py": "the Fed's rate of the pound",
}
ASKS = re.compile(r"\burlopen\(|\bHTTPSConnection\(|\bmessage\(\s*[A-Z\w.]*ASK")


@pytest.mark.parametrize("source", SOURCES)
def test_every_price_source_gives_a_pence_line_and_a_pounds_line_in_its_currency(
    source: str, tmp_path: Path
) -> None:
    hear, venues = SOURCES[source]
    for line, (_, told, price) in TOLD.items():
        (root := tmp_path / line.symbol).mkdir()
        assert hear(root, line, told) == (price if line.venue in venues else None), line.symbol


def test_a_price_source_missing_from_the_table_is_red() -> None:
    """A new vendor of the collector, or a new module that asks outside, has no unit until its
    row is here; a row no module hears is stale."""
    found = {
        path.relative_to(ROOT).as_posix()
        for folder in ("desk", "lab")
        for path in (ROOT / folder).rglob("*.py")
        if ASKS.search(path.read_text(encoding="utf-8"))
    }
    assert found == set(HEARS) | set(NO_PRICE)
    assert set().union(*HEARS.values()) == set(SOURCES)


@pytest.mark.parametrize("source", bars.Source)
def test_a_daily_price_in_pence_among_pounds_never_reaches_the_store_from_any_source(
    source: bars.Source, tmp_path: Path
) -> None:
    day = NOON.date()
    with bars.writing(tmp_path / bars.LIVE, bars.Source.IBKR) as held:
        held.days(PENCE, [replace(_bar("55.30"), day=day + timedelta(n)) for n in (-1, 1)])
    with bars.writing(tmp_path / bars.LIVE, source) as held:
        assert held.days(PENCE, [_bar("5534")]) == 0
        assert "in another unit" in held.astray[0] and source.value in held.astray[0]
        assert held.days(PENCE, [_bar("55.34")]) == 1


def test_a_daily_move_over_three_times_that_no_split_explains_is_refused_and_named(
    tmp_path: Path,
) -> None:
    day = NOON.date()
    split = replace(DOLLARS, splits=frozenset({(day, Decimal("0.2"))}))
    cases = (
        (DOLLARS, "585", 0),
        (split, "20", 1),
        (DOLLARS, "40", 1),
        (DOLLARS, "30", 0),
        (DOLLARS, "300", 1),
    )
    for n, (line, close, kept) in enumerate(cases):
        store = tmp_path / str(n) / bars.LIVE
        store.parent.mkdir()
        with bars.writing(store, bars.Source.IBKR) as held:
            held.days(line, [replace(_bar("100"), day=day - timedelta(1))])
        with bars.writing(store, bars.Source.ARCHIVE) as held:
            assert held.days(line, [_bar(close)]) == kept, close
            assert bool(held.astray) == (not kept), close
            if not kept:
                assert line.symbol in held.astray[0] and str(day) in held.astray[0]


def test_a_price_whose_unit_is_not_known_is_refused_by_name_and_its_answer_kept(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """No kept listing gives SGLN's unit: the vendor's answer is kept and the price is not. A
    listing kept for a later day is not read back; once the day's own is held, it is read right."""
    day, code = _collect(tmp_path, "eodhd", PENCE, "5534")
    words = f"SGLN {day}: eodhd's 5534 refused: the broker's unit for the line is not known"
    assert code == 0 and capsys.readouterr().err.count(words) == 1
    assert collector.prices(tmp_path, day) == ([], [words])
    with closing(sqlite3.connect(tmp_path / bars.HISTORY)) as db:
        assert db.execute("SELECT count(*) FROM price").fetchone() == (0,)
        assert db.execute("SELECT body FROM raw WHERE source = 'eodhd'").fetchone()
    late = _keep_listings(tmp_path, day + timedelta(1))
    assert collector.prices(tmp_path, day) == ([], [words])
    late.rename(late.with_name(f"{day}.json"))
    priced, refused = collector.prices(tmp_path, day)
    assert [(p.told, p.unit, p.close) for p in priced] == [("5534", 100, Decimal("55.34"))]
    assert not refused


@pytest.mark.parametrize("told", ["None", "NaN", "0", "-1"])
def test_an_answer_that_is_no_price_is_refused_by_name(tmp_path: Path, told: str) -> None:
    day = date(2026, 12, 8)
    _old_store(tmp_path, day, {"AAPL": told})
    refusal = f"AAPL {day}: tiingo's {told} refused: it is no price"
    assert collector.prices(tmp_path, day) == ([], [refusal])


def _old_store(root: Path, day: date, told: dict[str, str]) -> None:
    """A store as the collector left it before a price had its unit: no table of prices."""
    with closing(sqlite3.connect(root / bars.HISTORY)) as db, db:
        for table in collector.SCHEMA[:2]:
            db.execute(table)
        rows = [(collector.PRICE, "tiingo", s, str(day), value) for s, value in told.items()]
        db.executemany("INSERT INTO fact VALUES (?, ?, ?, ?, ?)", rows)


def test_prices_held_before_units_were_kept_are_read_right_and_none_is_changed(
    tmp_path: Path,
) -> None:
    day = date(2026, 12, 8)
    _old_store(tmp_path, day, {line.symbol: told for line, (_, told, _p) in TOLD.items()})
    _keep_listings(tmp_path, day)
    with closing(sqlite3.connect(tmp_path / bars.HISTORY)) as db:
        before = db.execute("SELECT * FROM fact").fetchall()
        priced, refused = collector.prices(tmp_path, day)
        assert db.execute("SELECT * FROM fact").fetchall() == before
    assert {p.subject: p.close for p in priced} == {x.symbol: TOLD[x][2] for x in TOLD}
    assert not refused


def test_a_price_is_turned_once_on_entry_and_a_later_change_of_unit_leaves_it(
    tmp_path: Path,
) -> None:
    kept = _keep_listings(tmp_path, date(2026, 8, 31))
    day, _ = _collect(tmp_path, "eodhd", PENCE, "5534")
    kept.unlink()
    (one,), _ = collector.prices(tmp_path, day)
    assert (one.told, one.unit, one.close) == ("5534", 100, Decimal("55.34"))


def test_a_pound_funds_day_moved_by_the_pounds_rate_is_refused_by_the_writer_and_named(
    tmp_path: Path,
) -> None:
    day = datetime(2026, 12, 8, 15, 0, tzinfo=UTC).date()

    def bar(close: str, on: int = 0) -> Bar:
        return Bar(day + timedelta(on), *(Decimal(close),) * 4, 1000)

    cases = (
        (POUNDS, "150", True, 0),
        (POUNDS, "66.67", True, 0),
        (POUNDS, "105", True, 1),
        (DOLLARS, "150", True, 1),
        (POUNDS, "150", False, 1),
    )
    for n, (line, close, rated, kept) in enumerate(cases):
        store = tmp_path / str(n) / bars.LIVE
        store.parent.mkdir()
        with bars.writing(store, bars.Source.IBKR) as held:
            held.days(line, [bar("100", -1), bar("100", 1)])
            if rated:
                held.days(POUND, [bar("1.5", on) for on in (-1, 0, 1)])
        with bars.writing(store, bars.Source.ARCHIVE) as held:
            assert held.days(line, [bar(close)]) == kept, (line.symbol, close, rated)
            assert bool(held.astray) == (not kept), (line.symbol, close, rated)
            if not kept:
                told = held.astray[0]
                assert line.symbol in told and str(day) in told and "archive" in told


def test_a_pound_funds_daily_close_given_in_dollars_is_refused_on_entry_and_a_real_move_kept(
    tmp_path: Path,
) -> None:
    day = date(2026, 12, 8)  # a Tuesday, both venues open, one day held before it only
    before = day - timedelta(1)

    def bar(on: date, price: str) -> Bar:
        return Bar(on, *(Decimal(price),) * 4, 1000)

    cases = ((POUNDS, "125", 0), (POUNDS, "80", 0), (POUNDS, "110", 1), (DOLLARS, "125", 1))
    for n, (line, close, kept) in enumerate(cases):
        store = tmp_path / str(n) / bars.LIVE
        store.parent.mkdir()
        with bars.writing(store, bars.Source.IBKR) as held:
            held.days(POUND, [bar(before, "1.25"), bar(day, "1.25")])
            held.days(line, [bar(before, "100")])
        with bars.writing(store, bars.Source.ARCHIVE) as held:
            assert held.days(line, [bar(day, close)]) == kept, (line.symbol, close)
            assert bool(held.astray) == (not kept), (line.symbol, close)
            if not kept:
                assert line.symbol in held.astray[0] and str(day) in held.astray[0]


def test_an_archive_day_in_a_hole_of_the_old_desks_days_is_refused_by_name_and_the_broker_fills_it(
    tmp_path: Path,
) -> None:
    day, line = NOON.date(), DOLLARS
    before, after, beyond = (day + timedelta(n) for n in (-1, 1, 3))
    cases = (
        (bars.Source.ARCHIVE, day, 0),
        (bars.Source.IBKR, day, 1),
        (bars.Source.ARCHIVE, after, 1),  # replaces an old day: no hole
        (bars.Source.ARCHIVE, beyond + timedelta(1), 1),
    )
    for n, (source, when, kept) in enumerate(cases):
        store = tmp_path / str(n) / bars.LIVE
        store.parent.mkdir()
        with bars.writing(store, bars.Source.DATABASE) as held:
            old = [replace(_bar("40.42"), day=d) for d in (before, after, beyond)]
            assert held.days(line, old) == 3
        with bars.writing(store, source) as held:
            assert held.days(line, [replace(_bar("50.79"), day=when)]) == kept, (source, when)
            assert bool(held.astray) == (not kept), (source, when)
            if not kept:
                told = held.astray[0]
                assert line.symbol in told and str(when) in told, told
                assert "archive" in told and "old desk" in told, told


def test_a_pound_funds_dollar_day_is_refused_beside_days_of_any_source_and_a_geared_fall_is_kept(
    tmp_path: Path,
) -> None:
    """RB-919: IITU's first days sat in dollars among old-desk and archive days."""
    day = date(2015, 11, 24)
    plain, geared = Line("IITU", "LSE", "GBP", 1), Line("3LGO", "LSE", "GBP", 3)

    def bar(close: str, on: int = 0) -> Bar:
        return Bar(day + timedelta(on), *(Decimal(close),) * 4, 1000)

    archive, old, broker = bars.Source.ARCHIVE, bars.Source.STOOQ_DAILY, bars.Source.IBKR
    cases = (
        (plain, archive, archive, "150", 0),
        (plain, old, broker, "66.67", 0),
        (plain, archive, archive, "120", 1),
        (geared, archive, archive, "66.67", 1),
    )
    for n, (line, beside, entering, close, kept) in enumerate(cases):
        store = tmp_path / str(n) / bars.LIVE
        store.parent.mkdir()
        with bars.writing(store, bars.Source.ARCHIVE) as held:
            held.days(POUND, [bar("1.5", on) for on in (-1, 0, 1)])
        with bars.writing(store, beside) as held:
            held.days(line, [bar("100", -1), bar("100", 1)])
        with bars.writing(store, entering) as held:
            assert held.days(line, [bar(close)]) == kept, (line.symbol, beside, close)
            assert bool(held.astray) == (not kept), (line.symbol, beside, close)
            if not kept:
                told = held.astray[0]
                assert line.symbol in told and str(day) in told and "pound" in told
