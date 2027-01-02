"""depth - HOW FAR BACK THE FREE PRICES GO, ASKED BEFORE ANY IS FETCHED (RB-1035).

`python -m lab.depth` asks the paper gateway (read only, as the history client) and the free
archive for the first day each has of each series the strategy pages wait for, span by span,
writes the answers with their date to depth.json in KESTREL2_DATA, and prints them. A series
REACHES when its first day lies in the first week of the oldest of the whole years the ladder's
folds want (`lab.folds.YEARS`); one no source reaches is named, so its pages are marked. No
history is fetched: at most a week of bars for a question. Not in a desk round. It prints too,
for each line held with daily prices, its first day, that day's source and its missing days."""

from __future__ import annotations

import json
import os
import sqlite3
import sys
from collections.abc import Callable, Iterator
from contextlib import closing
from dataclasses import asdict, dataclass
from datetime import UTC, date, datetime, timedelta
from functools import partial
from http.client import HTTPException
from pathlib import Path
from typing import BinaryIO, TypeVar

from desk import archive, audit, bars, history, paper
from desk.broker import Disconnected
from desk.lines import POLLED_LINES
from desk.store import Refused
from lab.depth_due import DEPTH_FILE
from lab.folds import YEARS
from lab.history_bars import HELD

DEPTH_INTRADAY = ("1m", "5m", "15m", "30m", "1h")
DEPTH_SPANS = (*DEPTH_INTRADAY, archive.DAILY)
#: what the waiting pages name that neither of the two sources here is asked for
NOT_ASKED = "FRED and ALFRED economic series, Coin Metrics, Binance"
Answered = TypeVar("Answered")


@dataclass(frozen=True)
class Series:
    """A wanted series: its name, the archive's, the broker's contract and what it shows."""

    name: str
    yahoo: str
    contract: tuple[object, ...]
    what: str = "TRADES"


@dataclass(frozen=True)
class Answer:
    """One source's answer for a series and span: its first day where it told one."""

    series: str
    span: str
    source: str
    first: str | None
    reaches: bool
    said: str


def _contract(
    symbol: str, kind: str, exchange: str, currency: str = "USD", primary: str = ""
) -> tuple[object, ...]:
    return (0, symbol, kind, "", 0, "", "", exchange, primary, currency)


def _series() -> Iterator[Series]:
    """What the pages wait for (RB-1035), then every leveraged London line the desk polls."""
    yield Series("DAX", "^GDAXI", _contract("DAX", "IND", "EUREX", "EUR"))
    for pair, name, quote in (("EUR", "EURUSD=X", "USD"), ("GBP", "GBPUSD=X", "USD"),
                              ("USD", "JPY=X", "JPY")):  # fmt: skip
        contract = _contract(pair, "CASH", "IDEALPRO", quote)
        yield Series(f"{pair}.{quote}", name, contract, "MIDPOINT")
    yield Series("US ten-year yield", "^TNX", _contract("TNX", "IND", "CBOE"))
    yield Series("US three-month yield", "^IRX", _contract("IRX", "IND", "CBOE"))
    yield Series("VIX", "^VIX", _contract("VIX", "IND", "CBOE"))
    yield Series("SPY", "SPY", _contract("SPY", "STK", "SMART", primary="ARCA"))
    yield Series("QQQ", "QQQ", _contract("QQQ", "STK", "SMART", primary="NASDAQ"))
    yield Series("oil (future)", "CL=F", _contract("CL", "CONTFUT", "NYMEX"))
    yield Series("gold (future)", "GC=F", _contract("GC", "CONTFUT", "COMEX"))
    yield Series("soybeans (future)", "ZS=F", _contract("ZS", "CONTFUT", "CBOT"))
    yield Series("bitcoin", "BTC-USD", _contract("BTC", "CRYPTO", "PAXOS"), "MIDPOINT")
    for line in POLLED_LINES:
        if line.venue == "LSE" and line.leverage > 1:
            fund = _contract(line.symbol, "STK", "SMART", line.currency, "LSEETF")
            yield Series(line.symbol, f"{line.symbol}.L", fund)


def _opens(now: datetime) -> date:
    """The end of the first week of the oldest whole year the folds want."""
    return date(now.year - YEARS, 1, 8)


def _archive(one: Series, now: datetime) -> Iterator[Answer]:
    born: date | None = None
    for span in (archive.DAILY, *DEPTH_INTRADAY):
        try:
            day = archive.first_day(one.yahoo, span, now, born)
            said = "no bar given" if day is None else "first day"
        except (OSError, HTTPException, ValueError) as refusal:
            day, said = None, str(refusal)
        born = day if span == archive.DAILY else born
        reaches = day is not None and day < _opens(now)
        yield Answer(
            one.name, span, "yahoo", None if day is None else day.isoformat(), reaches, said
        )


def _broker(question: Callable[[BinaryIO, paper.Send], Answered]) -> Answered | Refused:
    """One question on its own conversation: one left unanswered spoils no other."""

    def talk(wire: BinaryIO, send: paper.Send) -> Answered:
        paper.start(wire, send, paper.Door(history.CLIENT))
        return question(wire, send)

    seconds = history.ANSWER_SECONDS
    try:
        return paper.dial(paper.Slow(talk, seconds), 2 * seconds)
    except (OSError, Disconnected, ValueError) as refusal:
        return Refused(str(refusal))


def _ibkr(one: Series, clock: Callable[[], datetime]) -> Iterator[Answer]:
    """The broker tells a contract's first day, not each span's: a shorter span is asked for the
    one week that opens the years wanted. Raises history.Busy when a desk round starts."""
    wanted = _opens(clock())

    def ask(question: Callable[[BinaryIO, paper.Send], Answered]) -> Answered | Refused:
        if not history.quiet(clock()):
            raise history.Busy("a desk round runs: history is not asked now")
        return _broker(question)

    head = ask(lambda wire, send: history.first_of(wire, send, one.contract, one.what))
    first = None if isinstance(head, Refused) else head.isoformat()
    for span in DEPTH_SPANS:
        if isinstance(head, Refused):
            yield Answer(one.name, span, "ibkr", None, False, head.reason)
        elif span == archive.DAILY or head >= wanted:
            yield Answer(one.name, span, "ibkr", first, head < wanted, "first day of any bar")
        else:
            week = partial(history.week, contract=one.contract, what=one.what,
                           day=wanted, timeframe=span)  # fmt: skip
            got = ask(week)
            said = got.reason if isinstance(got, Refused) else f"{got} bars in the week to {wanted}"
            reaches = not isinstance(got, Refused) and got > 0
            yield Answer(one.name, span, "ibkr", None, reaches, said)


def _told(answers: list[Answer], year: int) -> str:
    """Every answer on a line, then the series and spans no source reaches."""
    lines = [
        f"{a.series} {a.span} {a.source}: {a.first or 'first day not told'}, "
        f"{'reaches' if a.reaches else 'SHORT of'} {year} ({a.said})"
        for a in answers
    ]
    reached = {(a.series, a.span) for a in answers if a.reaches}
    short: dict[str, list[str]] = {}
    for a in answers:
        if a.source == "yahoo" and (a.series, a.span) not in reached:
            short.setdefault(a.series, []).append(a.span)
    lines += [
        f"SHORT of {year} at every source, mark its pages: {name} "
        + " ".join(sorted(spans, key=DEPTH_SPANS.index))
        for name, spans in short.items()
    ]
    lines.append(f"NOT ASKED (no depth known): {NOT_ASKED}")
    return "".join(f"{line}\n" for line in lines)


def _line_held(live: Path, venue: str, symbol: str) -> str:
    """One held line's first day, its source, and the sessions missing up to its last day."""
    try:
        line = audit.line_of(venue, symbol)
    except KeyError:
        return f"{symbol} not known: no venue {venue}"
    days = [bar.day for bar in bars.daily(live, line)]
    if not days:
        return f"{symbol} holds no daily bar now"
    first, last = days[0], days[-1]
    said = f"{symbol} held from {first} ({bars.by_day(live, line)[first].value}), "
    try:
        gone = len(line.holes(days, first, last - timedelta(1)))
    except ValueError as unknown:  # a year no calendar covers: said, never counted as none
        return f"{said}missing days not known: {unknown}"
    return f"{said}{gone} {'day' if gone == 1 else 'days'} missing to {last}"


def _held(home: Path) -> str:
    """Every line the store keeps daily prices for, a line each; no store is said, not empty."""
    live = home / bars.LIVE
    file = bars.files(live)[bars.DAILY]
    if not file.is_file():
        return f"HELD not known: no history database at {file}\n"
    with closing(sqlite3.connect(f"{file.as_uri()}?mode=ro", uri=True, timeout=bars.WAIT)) as db:
        kept = sorted(db.execute(HELD, (bars.DAILY,)).fetchall())
    return "".join(f"{_line_held(live, venue, symbol)}\n" for venue, symbol in kept)


def main(home: Path, now: datetime, clock: Callable[[], datetime]) -> int:
    """Ask, keep and print; exit 1, nothing kept, when a desk round runs or starts meanwhile."""
    try:
        if not history.quiet(now):
            raise history.Busy("a desk round runs: history is not asked now")
        answers = [a for one in _series() for a in (*_ibkr(one, clock), *_archive(one, now))]
    except history.Busy as busy:
        sys.stderr.write(f"{busy}\n")
        return 1
    record = {"asked": now.isoformat(), "years": YEARS, "answers": [asdict(a) for a in answers]}
    (home / DEPTH_FILE).write_text(json.dumps(record, indent=1), "utf-8")
    sys.stdout.write(_told(answers, _opens(now).year) + _held(home))
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(os.environ["KESTREL2_DATA"]), datetime.now(UTC), lambda: datetime.now(UTC)))
