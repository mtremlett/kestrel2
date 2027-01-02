"""collector - THE FREE COLLECTOR: `python -m desk.collector`, run once a day (R-RUNNER-15). It
asks the free tiers the desk already holds a key for, a few dozen calls a day, and keeps
what they say before any use is made of it, because history a free tier does not keep cannot
be bought back (BIC-06, DAT-01). Seven kinds of fact land in the one store (the long database
of desk.bars): a PRICE second opinion on each US line's last session (Massive, Tiingo; EODHD one
London line a day), MACRO series (FRED, BLS, BEA, EIA), EARNINGS dates (Finnhub), a company's
past QUARTERS of earnings (Alpha Vantage, desk.earnings_history), its past DIVIDENDS (the same,
desk.dividends), NEWS with the moment each was published (Finnhub, Marketaux, GNews) and the
LISTING status of every American symbol, listed and left (Alpha Vantage; `listed`). Every
answer is also kept raw and timestamped, under its source and subject; a notice of a limit is
not one: its question is owed (desk.free_asks) and asked first at the next run. A PRICE is kept
as the vendor told it and, beside that, turned once into its line's currency by the unit the
broker lists the line in; one whose unit is not known is refused by name, and `prices` is the
only reader of either (RB-362).

A key is read from the environment as <NAME>_API_KEY and goes into an address and nowhere
else: nothing prints or stores an address. A source with no key is skipped, saying which; one
that fails is told by name and kind of fault, and the others carry on. The command ends 0 if
every source with a key was kept, 1 with the reason otherwise or if no source had a key.
NewsAPI and Trading 212 are never asked.

A price is asked of the last session its own market has ENDED by the moment of the run, by the
one calendar, and of the one before it where its vendor had not told that yet: at 22:15 UK many
have not published the day, so a silence is said and asked again, never kept as an answer."""

from __future__ import annotations

import csv
import io
import json
import os
import re
import sqlite3
import sys
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import closing
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from http.client import HTTPException
from pathlib import Path
from typing import Any, NamedTuple
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from desk import bars, dividends, earnings_history, free_asks, listing, venues
from desk.bars_parts import holding, named
from desk.earnings_history import Fact as Fact  # its callers name it here
from desk.lines import LINES

Ask = Callable[[str], bytes]
PRICE, MACRO, EARNINGS, NEWS = "price", "macro", "earnings", "news"
LISTING = "listing"  #: a symbol, listed or left, with the day it left
LISTING_SOURCE = "alphavantage-listing"
FIRST_PRINT = "first"  #: a macro figure as first published, kept with its release day
FIRST_SERIES = (  #: the figures waiting strategies read as first published
    "RSAFS INDPRO HOUST PERMIT UNRATE CCSA NFCI HTRUCKSSAAR USCONS TEMPHELPS"
    " CPIAUCSL CPILFESL PPIACO"  # the last three: consumer prices, core, producer prices
).split()
SCHEMA = (
    "CREATE TABLE IF NOT EXISTS raw (source TEXT NOT NULL, subject TEXT NOT NULL,"
    " fetched TEXT NOT NULL, body BLOB NOT NULL)",
    "CREATE TABLE IF NOT EXISTS fact (kind TEXT NOT NULL, source TEXT NOT NULL,"
    " subject TEXT NOT NULL, at TEXT NOT NULL, value TEXT NOT NULL,"
    " PRIMARY KEY (kind, source, subject, at, value)) WITHOUT ROWID",
    # a price fact in its line's currency, beside the fact's own words (told) and their unit
    "CREATE TABLE IF NOT EXISTS price (subject TEXT NOT NULL, source TEXT NOT NULL,"
    " at TEXT NOT NULL, told TEXT NOT NULL, unit INTEGER NOT NULL, close TEXT NOT NULL,"
    " PRIMARY KEY (subject, source, at, told)) WITHOUT ROWID",
    free_asks.OWED_TABLE,
)
SERIES = (
    "DGS10 DGS2 T10Y2Y VIXCLS VXVCLS BAMLH0A0HYM2 FEDFUNDS CPIAUCSL UNRATE CPILFESL T10Y3M TB3MS"
    " GS10 BAA DGS1 DGS3MO DFII20 DTP30A28 T10YIE RRSFS INDPRO HOUST PCU3222113222110"
    " IRLTLT01GBM156N IR3TIB01GBM156N"  # Britain's ten-year gilt yield, three-month rate
    " DGS3 DGS5 DGS7 T5YIE DEXUSEU DEXJPUS DEXUSUK DEXCAUS DEXSZUS DEXUSAL DEXUSNZ"
    " IR3TIB01USM156N IR3TIB01EZM156N IR3TIB01JPM156N IR3TIB01CAM156N IR3TIB01CHM156N"
    " IR3TIB01AUM156N IR3TIB01NZM156N"  # US yields, inflation, dollar rates, interbank rates
    " INTDSRUSM193N VXOCLS UMCSENT DGS1MO IRSTCI01USM156N"  # discount, old VIX, sentiment
    " THREEFF1 THREEFF2 THREEFF3 THREEFF4 THREEFF5"  # the fitted forward rates
    " THREEFF6 THREEFF7 THREEFF8 THREEFF9 THREEFF10 IUDSOIA DGS6MO DGS20 DGS30"  # SONIA
    " CBBTCUSD DEXBZUS DEXMXUS IRLTLT01JPM156N IR3TIB01MXM156N"  # bitcoin, Brazil, Mexico, Japan
    " RBAUBIS RBBRBIS RBCABIS RBCHBIS RBXMBIS RBGBBIS RBJPBIS RBMXBIS RBUSBIS"  # real FX indexes
    " IRSTCI01BRM156N PCOPPUSDM"  # Brazil overnight (not 3-month), copper (monthly)
    " CSCICP03USM665S"  # OECD US confidence: history only, it ends January 2024
).split()
FROM_ITS_FIRST_YEARS = timedelta(
    days=365
)  #: a series held from before this far back was once asked whole
BLS_SERIES = ("CUUR0000SA0", "LNS14000000", "CES0000000001")  #: CPI, unemployment, payrolls
A_PRICE = re.compile(r"\d+(\.\d+)?")  #: a price as a vendor writes one; nought is none
_NEWEST_FIVE = "&limit=5"  #: FRED's ask for the newest five figures, dropped to ask for all
_KNOWN = (
    "SELECT subject FROM fact WHERE kind = 'macro' AND source = ?"
    " GROUP BY subject HAVING min(at) < ?",
)
HUNDREDFOLD = (Decimal(50), Decimal(200))  #: "about a hundred times": a close in pence for pounds
AHEAD = timedelta(days=14)  #: how far ahead earnings dates are asked for
US = tuple(line.symbol for line in LINES if line.venue == "US")
LONDON = tuple(line.symbol for line in LINES if line.venue == "LSE")


class Price(NamedTuple):
    """A vendor's close of a day: as told, the unit that is in, and in the line's currency."""

    subject: str
    source: str
    at: str
    told: str
    unit: int
    close: Decimal


@dataclass(frozen=True)
class Source:
    """A vendor's service: its name, its key's name, the kind of fact it gives, the questions
    it is asked for a day (a subject and an address, given the key) and how an answer is read."""

    name: str
    key: str
    kind: str
    asks: Callable[[str, date], Iterator[tuple[str, str]]]
    read: Callable[[str, Any, date], Iterator[Fact]]
    parse: Callable[[bytes], Any] = field(
        default=lambda body: json.loads(body, parse_float=Decimal)
    )
    venue: str = "US"  #: the market whose sessions its days are


def _utc(moment: str | int) -> str:
    if isinstance(moment, int):
        return datetime.fromtimestamp(moment, UTC).isoformat()
    when = datetime.fromisoformat(moment)
    if when.tzinfo is None:
        raise ValueError(f"a moment in no time zone: {moment}")
    return when.astimezone(UTC).isoformat()


def _massive(key: str, day: date) -> Iterator[tuple[str, str]]:
    address = "https://api.massive.com/v2/aggs/grouped/locale/us/market/stocks/"
    yield "grouped", f"{address}{day}?adjusted=true&apiKey={key}"


def _massive_read(_: str, answer: Any, day: date) -> Iterator[Fact]:
    for row in answer.get("results", []):  # absent on a day the market was shut
        if row["T"] in US:
            yield Fact(PRICE, row["T"], str(day), str(row["c"]))


def _tiingo(key: str, day: date) -> Iterator[tuple[str, str]]:
    for symbol in US:
        address = f"https://api.tiingo.com/tiingo/daily/{symbol}/prices?startDate={day}"
        yield symbol, f"{address}&endDate={day}&token={key}"


def _tiingo_read(symbol: str, answer: Any, _: date) -> Iterator[Fact]:  # EODHD's shape too
    for row in answer:
        yield Fact(PRICE, symbol, row["date"][:10], str(row["close"]))


def _eodhd(key: str, day: date) -> Iterator[tuple[str, str]]:
    """The London audit sample: one line a day, the lines taking turns, so all are audited."""
    symbol = LONDON[day.toordinal() % len(LONDON)]
    address = f"https://eodhd.com/api/eod/{symbol}.LSE?fmt=json&from={day}&to={day}"
    yield symbol, f"{address}&api_token={key}"


def _alpha(key: str, day: date) -> Iterator[tuple[str, str]]:
    """A second London audit line a day, the turn after EODHD's, so each day two are audited."""
    symbol = LONDON[(day.toordinal() + 1) % len(LONDON)]
    address = "https://www.alphavantage.co/query?function=TIME_SERIES_DAILY&outputsize=compact"
    yield symbol, f"{address}&symbol={symbol}.LON&apikey={key}"


def _alpha_read(symbol: str, answer: Any, day: date) -> Iterator[Fact]:
    row = answer["Time Series (Daily)"].get(str(day))  # absent on a day the exchange was shut
    if row:
        yield Fact(PRICE, symbol, str(day), row["4. close"])


def _fred(key: str, _: date) -> Iterator[tuple[str, str]]:
    address = "https://api.stlouisfed.org/fred/series/observations?file_type=json&limit=5"
    for series in SERIES:
        yield series, f"{address}&sort_order=desc&series_id={series}&api_key={key}"


def _fred_read(series: str, answer: Any, _: date) -> Iterator[Fact]:
    for row in answer["observations"]:
        if row["value"] != ".":  # FRED's mark for a day with no figure
            yield Fact(MACRO, series, row["date"], row["value"])


def _fred_first(key: str, _: date) -> Iterator[tuple[str, str]]:
    """Each figure as first released (FRED's output type 4), from January 1994: asked over every
    real-time day, since FRED's own window is today alone."""
    address = "https://api.stlouisfed.org/fred/series/observations?file_type=json&output_type=4"
    address += "&realtime_start=1776-07-04&realtime_end=9999-12-31&observation_start=1994-01-01"
    for series in FIRST_SERIES:
        yield series, f"{address}&series_id={series}&api_key={key}"


def _first_read(series: str, answer: Any, _: date) -> Iterator[Fact]:
    for row in answer["observations"]:
        if row["value"] != ".":
            yield Fact(FIRST_PRINT, series, row["date"], f"{row['value']} {row['realtime_start']}")


def _bls(key: str, _: date) -> Iterator[tuple[str, str]]:
    for series in BLS_SERIES:
        address = "https://api.bls.gov/publicAPI/v2/timeseries/data/"
        yield series, f"{address}{series}?registrationkey={key}"


def _bls_read(series: str, answer: Any, _: date) -> Iterator[Fact]:
    for row in answer["Results"]["series"][0]["data"]:
        if row["period"] != "M13":  # the year's average, not a month
            yield Fact(MACRO, series, f"{row['year']}-{row['period'][1:]}", row["value"])


def _eia(key: str, _: date) -> Iterator[tuple[str, str]]:
    address = "https://api.eia.gov/v2/petroleum/pri/spt/data/?frequency=daily&data[0]=value"
    sort = "sort[0][column]=period&sort[0][direction]=desc&length=5"
    yield "RWTC", f"{address}&facets[series][]=RWTC&{sort}&api_key={key}"


def _eia_read(series: str, answer: Any, _: date) -> Iterator[Fact]:
    for row in answer["response"]["data"]:
        yield Fact(MACRO, series, row["period"], str(row["value"]))


def _bea(key: str, day: date) -> Iterator[tuple[str, str]]:
    address = "https://apps.bea.gov/api/data/?method=GetData&datasetname=NIPA&TableName=T10101"
    years = f"{day.year - 1},{day.year}"
    yield "T10101", f"{address}&Frequency=Q&Year={years}&ResultFormat=JSON&UserID={key}"


def _bea_read(table: str, answer: Any, _: date) -> Iterator[Fact]:
    for row in answer["BEAAPI"]["Results"]["Data"]:
        if row["LineNumber"] == "1":  # real GDP, percent change on the quarter
            yield Fact(MACRO, f"{table}-GDP", row["TimePeriod"], row["DataValue"])


def _earnings(key: str, day: date) -> Iterator[tuple[str, str]]:
    address = "https://finnhub.io/api/v1/calendar/earnings"
    yield "calendar", f"{address}?from={day}&to={day + AHEAD}&token={key}"


def _earnings_read(_: str, answer: Any, _day: date) -> Iterator[Fact]:
    for row in answer["earningsCalendar"]:
        if row["symbol"] in US:
            yield Fact(EARNINGS, row["symbol"], row["date"], row.get("hour") or "")


def _listing(key: str, _: date) -> Iterator[tuple[str, str]]:
    address = "https://www.alphavantage.co/query?function=LISTING_STATUS"
    for state in ("active", "delisted"):
        yield state, f"{address}&state={state}&apikey={key}"


def _listing_read(state: str, answer: Any, _: date) -> Iterator[Fact]:
    """A left symbol told with no day is in the raw answer only: when it left is not known."""
    if not answer:  # the whole market is never empty: a fault's words read as no rows
        raise ValueError("a listing answer with no symbol")
    for row in answer:
        left = "" if state == "active" else row["delistingDate"]
        if state == "active" or left not in (None, "", "null"):
            yield Fact(LISTING, row["symbol"], left, state)


def _page(subject: str, address: str) -> Callable[[str, date], Iterator[tuple[str, str]]]:
    """A question that is the same every day: its subject and its address, the key put last."""
    return lambda key, _day: iter([(subject, address + key)])


def _csv(body: bytes) -> list[dict[str, str]]:
    return list(csv.DictReader(io.StringIO(body.decode("utf-8"))))


def _reports_read(_: str, answer: Any, day: date) -> Iterator[Fact]:
    for row in answer:  # a rate-limit note comes as JSON: no symbol column, so a loud KeyError
        if row["symbol"] in US and row["reportDate"] <= str(day + AHEAD):
            yield Fact(EARNINGS, row["symbol"], row["reportDate"], "")


def _news(name: str, at: str, rows: str, title: str = "title") -> Callable[..., Iterator[Fact]]:
    """The reader of a vendor's news: where its answer keeps the moment, rows and words."""
    return lambda _subject, answer, _day: (
        Fact(NEWS, name, _utc(row[at]), row[title]) for row in (answer[rows] if rows else answer)
    )


_REPORTS = "https://www.alphavantage.co/query?function=EARNINGS_CALENDAR&horizon=3month&apikey="
_reports = _page("calendar", _REPORTS)
_finnhub = _page("general", "https://finnhub.io/api/v1/news?category=general&token=")
_market = _page("all", "https://api.marketaux.com/v1/news/all?language=en&api_token=")
_GNEWS = "https://gnews.io/api/v4/top-headlines?category=business&lang=en&apikey="
_gnews = _page("business", _GNEWS)
SOURCES = (
    Source("massive", "MASSIVE", PRICE, _massive, _massive_read),
    Source("tiingo", "TIINGO", PRICE, _tiingo, _tiingo_read),
    Source("eodhd", "EODHD", PRICE, _eodhd, _tiingo_read, venue="LSE"),
    Source("alphavantage", "ALPHAVANTAGE", PRICE, _alpha, _alpha_read, venue="LSE"),
    Source("fred", "FRED", MACRO, _fred, _fred_read),
    Source(  # here, well apart from its vendor's other calls
        "alphavantage-dividends",
        "ALPHAVANTAGE",
        dividends.PAST_DIVIDEND,
        dividends.asks,
        dividends.facts,
        bytes,
    ),
    Source("fred-first", "FRED", FIRST_PRINT, _fred_first, _first_read),
    Source("bls", "BLS", MACRO, _bls, _bls_read),
    Source(LISTING_SOURCE, "ALPHAVANTAGE", LISTING, _listing, _listing_read, _csv),
    Source("eia", "EIA", MACRO, _eia, _eia_read),
    Source("bea", "BEA", MACRO, _bea, _bea_read),
    Source("finnhub", "FINNHUB", EARNINGS, _earnings, _earnings_read),
    Source("alphavantage-earnings", "ALPHAVANTAGE", EARNINGS, _reports, _reports_read, _csv),
    Source("finnhub-news", "FINNHUB", NEWS, _finnhub, _news("finnhub", "datetime", "", "headline")),
    Source("marketaux", "MARKETAUX", NEWS, _market, _news("marketaux", "published_at", "data")),
    Source("gnews", "GNEWS", NEWS, _gnews, _news("gnews", "publishedAt", "articles")),
    Source(  # last, well apart from its vendor's other calls
        "alphavantage-quarters",
        "ALPHAVANTAGE",
        earnings_history.PAST_QUARTER,
        earnings_history.asks,
        earnings_history.facts,
        bytes,
    ),
)
NAMES = tuple(dict.fromkeys(source.key for source in SOURCES))


def _ended(venue: str, now: datetime) -> tuple[date, date]:
    """The venue's last two sessions that had ended by now, newest first, by the one calendar
    (`desk.venues`): never the clock's date alone, which named Friday on a Monday night."""
    today = now.astimezone(UTC).date()
    days = venues.sessions(venue, today - timedelta(days=14), today)
    over = [day for day in days if venues.hours(venue, day).auction <= now]
    return over[-1], over[-2]


def _ask(address: str) -> bytes:
    with urlopen(Request(address), timeout=30) as answer:  # noqa: S310
        return bytes(answer.read())


def _held(store: sqlite3.Connection, source: Source, day: date) -> set[str]:
    """The subjects whose price of a day the source has told; its grouped answer tells them all."""
    if source.kind != PRICE:
        return set()
    told = "SELECT subject FROM fact WHERE kind = ? AND source = ? AND at = ?"
    held = {row[0] for row in store.execute(told, (PRICE, source.name, str(day)))}
    return held | {"grouped"} if held else held


def _keep(
    store: sqlite3.Connection,
    file: Path,
    source: Source,
    day: date,
    key: str,
    ask: Ask,
    at: str,
    only: set[str] | None,
    done: set[tuple[str, str, str]],
) -> tuple[bool, str]:
    """Keep a source's answers: raw first, then each fact it reads. A price already told, or a
    question answered earlier in this run (done), is not asked again. Returns whether any answer
    was kept, and what a price source has not told or was given a notice for, in words."""
    held = _held(store, source, day)
    when = str(day) if source.kind == PRICE else ""  # other questions are the same on any day
    asks = [
        (subject, address)
        for subject, address in source.asks(key, day)
        if subject not in held
        and (only is None or subject in only)
        and (source.name, subject, when) not in done
    ]
    if source.kind == MACRO:  # a series not yet held from its first years is asked whole, once
        known = {
            row[0] for row in store.execute(*_KNOWN, (source.name, str(day - FROM_ITS_FIRST_YEARS)))
        }
        asks = [(s, a if s in known else a.replace(_NEWEST_FIVE, "")) for s, a in asks]
    if not asks:
        return False, ""
    answers, noticed = free_asks.answers(asks, ask)
    with store:  # owns the rollback from the BEGIN on: one short write, all or none
        store.execute("BEGIN IMMEDIATE")  # a refusal here is the caller's `named` wait
        with holding(file, source.name, bool):  # taken above: the tag only (pid, job, source)
            for subject, body in answers:
                store.execute(
                    "INSERT INTO raw VALUES (?, ?, ?, ?)", (source.name, subject, at, body)
                )
                answer = source.parse(body)
                for fact in source.read(subject, answer, day):
                    store.execute(
                        "INSERT OR IGNORE INTO fact VALUES (?, ?, ?, ?, ?)",
                        (fact.kind, source.name, fact.subject, fact.at, fact.value),
                    )
                free_asks.settle(store, source.name, subject, when)
                done.add((source.name, subject, when))
            free_asks.owe(store, source.name, day, noticed)
    silent = {subject for subject, _ in answers} - _held(store, source, day)
    missing = silent if source.kind == PRICE else set()
    return bool(answers), free_asks.words(source.name, day, noticed, missing)


def _priced(store: sqlite3.Connection, root: Path, day: date) -> tuple[list[Price], list[str]]:
    """The day's price facts in their lines' currencies: as entered, or, if not entered yet,
    turned here by the unit the broker lists the line in; and each one refused, by name."""
    made = store.execute("SELECT 1 FROM sqlite_master WHERE name = 'price'").fetchone()
    rows = store.execute("SELECT * FROM price WHERE at = ?", (str(day),)) if made else ()
    entered = {row[:4]: row[4] for row in rows}
    facts = "SELECT subject, source, at, value FROM fact WHERE kind = ? AND at = ? ORDER BY 1, 2"
    units = listing.units(root / "desk", day, LINES)
    priced, refused = list[Price](), list[str]()
    for fact in store.execute(facts, (PRICE, str(day))):
        subject, source, at, told = fact
        unit = entered.get(fact, units.get(subject))
        close = Decimal(told if A_PRICE.fullmatch(told) else 0)
        if unit and close:
            priced.append(Price(subject, source, at, told, unit, close / unit))
        else:
            why = "it is no price" if unit else "the broker's unit for the line is not known"
            refused.append(f"{subject} {at}: {source}'s {told} refused: {why}")
    return priced, refused


def _in_scale(root: Path, priced: list[Price], day: date) -> tuple[list[Price], list[str]]:
    """The closes not about a hundred times the store's own close of the line and day, and each
    one that is, named: kept out of the entered prices only; `prices` still reads them all."""
    kept, off = list[Price](), list[str]()
    for one in priced:
        line = next((x for x in LINES if x.symbol == one.subject), None)
        try:
            held = bars.daily(root / bars.LIVE, line, since=day) if line else ()
        except (LookupError, FileNotFoundError):  # no store, or never this line: nothing to set by
            held = ()
        close = next((b.close for b in held if b.day == day), None)
        ratio = one.close / close if close else Decimal(1)
        low, high = HUNDREDFOLD
        if low <= ratio <= high or 1 / high <= ratio <= 1 / low:
            off.append(
                f"{one.subject} {one.at}: {one.source}'s {one.told} refused: a hundredfold off"
                f" the store's {close}"
            )
        else:
            kept.append(one)
    return kept, off


def prices(root: Path, day: date) -> tuple[list[Price], list[str]]:
    """THE ONE READER OF A VENDOR'S PRICE: every second opinion on a day's closes, each in its
    line's currency, and the refusals by name. Reads only: a missing store is loud."""
    address = (root / bars.HISTORY).as_uri() + "?mode=ro"
    with closing(sqlite3.connect(address, uri=True, timeout=bars.WAIT)) as store:
        return _priced(store, root, day)


def _disagreements(root: Path, now: datetime) -> list[str]:
    """Tickers whose vendors share no earnings date, each vendor as of its latest fetch at or
    before now (BIC-06): told, never settled. A vendor silent today counts by its last word."""
    latest: dict[str, str] = {}
    answers = list(_answers(root, EARNINGS, now))
    for name, fetched, _ in answers:
        latest[name] = max(fetched, latest.get(name, fetched))
    held: dict[str, dict[str, set[str]]] = {}
    for name, fetched, fact in answers:
        if fetched == latest[name]:
            held.setdefault(fact.subject, {}).setdefault(name, set()).add(fact.at)
    return [
        f"earnings {subject} disagree: "
        + " vs ".join(f"{name} {sorted(dates)}" for name, dates in sorted(by.items()))
        for subject, by in sorted(held.items())
        if len(by) > 1 and not set.intersection(*by.values())
    ]


def _collect(
    store: sqlite3.Connection,
    file: Path,
    source: Source,
    key: str,
    now: datetime,
    ask: Ask,
    days: Sequence[date],
    only: set[str] | None,
    done: set[tuple[str, str, str]],
) -> tuple[bool, list[str]]:
    """One source asked for each of the days, each on its own: whether any was kept, and each
    fault or silence in words."""
    kept, said, at = False, list[str](), now.astimezone(UTC).isoformat()
    for day in days:
        try:
            with named(file, bars.WAIT):  # one namer per wait, never one inside another
                got, words = _keep(store, file, source, day, key, ask, at, only, done)
            kept |= got  # nothing to ask is neither kept nor a fault
            said += [words] if words else []
        except bars.StoreWait as wait:  # its words hold the file and a pid, never the key
            said.append(f"{source.name}: {wait}")
        except HTTPError as refusal:  # its status only: the url holds the key
            said.append(f"{source.name}: HTTP {refusal.code}")
        except earnings_history.Refused as refused:  # our own words: company and quarter
            said.append(f"{source.name}: {refused}")
        except (OSError, HTTPException, ValueError, KeyError, TypeError, sqlite3.Error) as err:
            # the fault's words may hold the address, and so the key: only its kind is told
            said.append(f"{source.name}: {type(err).__name__}")
    return kept, said


def run(root: Path, env: Mapping[str, str], now: datetime, ask: Ask = _ask) -> int:
    """One collection into the store under root. Returns the command's exit code."""
    skipped: list[str] = []
    failed: list[str] = []
    kept = 0
    file = root / bars.HISTORY  # a wait for its lock ends in StoreWait: who, which, how long
    with closing(sqlite3.connect(file, timeout=bars.WAIT)) as store:
        with named(file, bars.WAIT):  # held at the start: loud, and nothing is asked or kept
            for table in SCHEMA:
                store.execute(table)
        done: set[tuple[str, str, str]] = set()
        by_name = {source.name: source for source in SOURCES}
        for day, name, subjects in free_asks.owed(store):  # owed first, the oldest day first
            source = by_name.get(name)
            key = env.get(f"{source.key}_API_KEY") if source else None
            if source and key:
                got, said = _collect(store, file, source, key, now, ask, (day,), subjects, done)
                kept += got
                failed += said
        for source in SOURCES:
            key = env.get(f"{source.key}_API_KEY")
            if not key:
                skipped.append(f"no {source.key}_API_KEY: {source.name} skipped")
                continue
            days = _ended(source.venue, now)[: 2 if source.kind == PRICE else 1]
            got, said = _collect(store, file, source, key, now, ask, days, None, done)
            kept += got
            failed += said
        for day in sorted({day for venue in ("LSE", "US") for day in _ended(venue, now)}):
            try:
                with named(file, bars.WAIT), store:
                    priced, refused = _priced(store, root, day)
                    priced, off = _in_scale(root, priced, day)
                    refused += off
                    rows = [(*one[:5], str(one.close)) for one in priced]
                    store.executemany("INSERT OR IGNORE INTO price VALUES (?, ?, ?, ?, ?, ?)", rows)
                    failed += refused
            except (bars.StoreWait, ValueError) as fault:  # the facts are kept: `prices` turns them
                failed.append(f"prices not entered: {fault}")
    failed.extend(_disagreements(root, now))
    sys.stderr.write("".join(f"{line}\n" for line in skipped + failed))
    return int(not kept and (bool(failed) or len(skipped) == len(SOURCES)))


def evening(root: Path, env: Mapping[str, str], now: datetime, ask: Ask = _ask) -> int:
    """The evening job's command: the collection, then its own verdict. When a price vendor had
    its key and no line of the newest ended session was priced, it says so and ends red, so the
    job runs again before the morning canary (RB-468); else it ends as the collection does."""
    code = run(root, env, now, ask)
    venues_keyed = {s.venue for s in SOURCES if s.kind == PRICE and env.get(f"{s.key}_API_KEY")}
    if not venues_keyed:
        return code
    newest = max(_ended(venue, now)[0] for venue in venues_keyed)
    if prices(root, newest)[0]:
        return code
    sys.stderr.write(f"the price vendors priced no line of {newest}: ask again before morning\n")
    return 1


def _answers(root: Path, kind: str, moment: datetime) -> Iterator[tuple[str, str, Fact]]:
    """Every fact of a kind re-read, oldest fetch first, from the raw answers fetched at or before
    a moment (BIC-06): each source's own read, with its name and fetch time; a later fetch is
    never seen."""
    if moment.tzinfo is None:
        raise ValueError(f"a moment in no time zone: {moment}")
    by_name = {source.name: source for source in SOURCES if source.kind == kind}
    marks = ",".join("?" * len(by_name))  # only marks enter the text; the names are bound
    address = (root / bars.HISTORY).as_uri() + "?mode=ro"  # read only: a missing store is loud
    with closing(sqlite3.connect(address, uri=True, timeout=bars.WAIT)) as store:
        rows = store.execute(  # one UTC isoformat both sides, so the text orders as the time
            f"SELECT source, subject, fetched, body FROM raw WHERE source IN ({marks})"  # noqa: S608 marks only
            " AND fetched <= ? ORDER BY fetched",
            (*by_name, moment.astimezone(UTC).isoformat()),
        ).fetchall()
    for name, subject, fetched, body in rows:
        source = by_name[name]
        day = _ended(source.venue, datetime.fromisoformat(fetched))[0]
        for fact in source.read(subject, source.parse(body), day):
            yield name, fetched, fact


def known(root: Path, symbol: str, moment: datetime) -> tuple[date, ...]:
    """The line's earnings dates as the collector knew them at a moment (BIC-06)."""
    told = {f.at for _, _, f in _answers(root, EARNINGS, moment) if f.subject == symbol}
    return tuple(sorted(date.fromisoformat(at) for at in told))


def macro(root: Path, series: str, moment: datetime) -> tuple[tuple[date, Decimal], ...]:
    """A macro series as the collector knew it at a moment (REG-07): each dated value from the
    raw answers fetched at or before then, a revision by the latest such fetch; FRED's '.' (no
    value) is never read, so no zero. A monthly series' 'YYYY-MM' is dated its first day."""
    facts = (f for _, _, f in _answers(root, MACRO, moment) if f.subject == series)
    held = {f.at: Decimal(f.value) for f in facts}
    return tuple(
        sorted(
            (date.fromisoformat(f"{at}-01" if len(at) == 7 else at), v) for at, v in held.items()
        )
    )


def listed(root: Path, moment: datetime) -> dict[str, date | None]:
    """Every American symbol as the collector knew it at a moment: a listed one with no last
    day, a left one with the day it left. From the newest run by then that had both lists, never
    one list of one run beside the other of another; before such a run, none is known."""
    if moment.tzinfo is None:
        raise ValueError(f"a moment in no time zone: {moment}")
    source = next(source for source in SOURCES if source.name == LISTING_SOURCE)
    address = (root / bars.HISTORY).as_uri() + "?mode=ro"
    with closing(sqlite3.connect(address, uri=True, timeout=bars.WAIT)) as store:
        newest = store.execute(  # one run's answers share their fetch time
            "SELECT subject, body FROM raw WHERE source = ?1 AND fetched = (SELECT fetched"
            " FROM raw WHERE source = ?1 AND fetched <= ?2 GROUP BY fetched"
            " HAVING count(DISTINCT subject) = 2 ORDER BY fetched DESC LIMIT 1)"
            " ORDER BY subject DESC",  # left first: listed again is listed
            (source.name, moment.astimezone(UTC).isoformat()),
        ).fetchall()
    symbols: dict[str, date | None] = {}
    for state, body in newest:
        for fact in source.read(state, source.parse(body), moment.date()):
            last = date.fromisoformat(fact.at) if fact.at else None
            held = symbols.get(fact.subject)
            symbols[fact.subject] = max(held, last) if held and last else last
    return symbols


def first_prints(root: Path, series: str, day: date) -> tuple[tuple[date, Decimal, date], ...]:
    """A series' months as first published and seen on a day: (month, figure, release day),
    only those released on or before it, oldest month first."""
    forever = datetime(9999, 12, 31, tzinfo=UTC)
    held = {
        f.at: f.value.split()
        for _, _, f in _answers(root, FIRST_PRINT, forever)
        if f.subject == series
    }
    seen = [
        (date.fromisoformat(at), Decimal(v), date.fromisoformat(r)) for at, (v, r) in held.items()
    ]
    return tuple(sorted(row for row in seen if row[2] <= day))


if __name__ == "__main__":
    sys.exit(evening(Path(os.environ["KESTREL2_DATA"]), os.environ, datetime.now(UTC)))
