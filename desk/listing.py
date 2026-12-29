"""listing - EACH LINE AS THE PAPER BROKER KNOWS IT: the broker's own number for it, the
exchange it lists it on, the unit it prices it in and its price steps. All of it is asked of
the broker, through the one door (desk/paper.py), and none of it is written down here: the
broker changes its steps, and it prices some London lines in pence and others in pounds.

Only questions are sent. A line the broker does not list exactly once as the desk's own
(its name, a share or fund, its currency, an exchange of its venue) is named Unlisted with
the reason, and the other lines carry on; an answer the desk cannot read stops the reading, and
a kept row it cannot trust is named on its line. The broker's answer does not change within a
day, so a desk asks once a UTC day and keeps the answer on its own record (kept)."""

from __future__ import annotations

import json
import os
import tempfile
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, BinaryIO

from desk import paper
from desk.lines import Line

ASK_LINE, ASK_STEPS = 9, 91  #: what this module sends: two questions, neither places an order
LISTED, LISTED_END, STEPS = "10", "52", "93"  #: the answers, by the gateway's own numbers
ROUTE = "SMART"  #: where the desk's orders will go: the broker's own router
#: The broker's names for the exchanges of each of the desk's venues, each seen from the
#: gateway on one of the desk's lines (London's shares on LSE, New York's on NYSE and BATS: the
#: research list's, 28 Nov). A line listed on any other is unlisted until its exchange is named.
EXCHANGES = {
    "LSE": frozenset({"LSEETF", "LSE"}),
    "US": frozenset({"NASDAQ", "ARCA", "NYSE", "BATS", "AMEX"}),
}
#: The exchange a line is asked under, by its venue: London's fund board, where the desk's own
#: London lines list (a share asked there came back as itself on LSE: 255 kept on 28 Nov);
#: a US line is left to SMART.
PRIMARY = {"LSE": "LSEETF", "US": ""}
SHAPE = "a listing of a shape the desk does not read: {}"
#: What the broker may multiply a currency's prices by: pounds alone are also priced in pence.
UNITS = {"GBP": (1, 100), "USD": (1,)}


def name(line: Line) -> str:
    """The broker's own spelling of a London line's name, which every question carries: a
    class of share after a dot, not a dash, and a name of one or two letters closed by a dot
    (BT-A is BT.A, RR is RR.; all nine such of the research list, asked of paper 4002 on
    28 Nov, were found so and none as spelt). A US line is asked as it is spelt."""
    if line.venue != "LSE":
        return line.symbol
    spelt = line.symbol.replace("-", ".")
    return spelt if len(spelt) > 2 else f"{spelt}."


def _number(text: str) -> bool:
    """Whether a text is one of the broker's numbers for a thing: plain digits alone."""
    return text.isascii() and text.isdigit()


@dataclass(frozen=True)
class Listing:
    """A line as the broker lists it."""

    line: Line
    contract: str  #: the broker's own lasting number for the line
    exchange: str  #: the exchange the broker lists it on
    magnifier: int  #: the broker's prices are the line's currency times this: 100 is pence
    #: From each price up, the step prices move in there; both in the line's currency.
    steps: tuple[tuple[Decimal, Decimal], ...]

    def __post_init__(self) -> None:
        """A number for the line, a unit its currency is priced in, and steps that are
        steps: from nothing up, each band above the last, each starting on its own step."""
        lows = [low for low, _ in self.steps]
        if not (
            (_number(self.contract) and int(self.contract) > 0)
            and self.magnifier in UNITS[self.line.currency]
            and all(
                low.is_finite() and step.is_finite() and step > 0 and low % step == 0
                for low, step in self.steps
            )
            and lows[:1] == [Decimal(0)]
            and lows == sorted(set(lows))
        ):
            raise ValueError(
                f"{self.line.symbol}: a listing the desk cannot trust: the broker's number "
                f"{self.contract!r}, prices {self.magnifier} times the currency, steps {self.steps}"
            )

    def floor(self, price: Decimal) -> Decimal:
        """The price the broker takes at or below this one: on its step for a price that
        high, and in its own unit. price is in the line's currency."""
        steps = [step for low, step in self.steps if low <= price] if price.is_finite() else []
        down = price // steps[-1] * steps[-1] if steps else Decimal(0)
        if down <= 0:
            raise ValueError(f"{self.line.symbol}: the broker has no price at or below {price}")
        return down * self.magnifier


@dataclass(frozen=True)
class Unlisted:
    """A line the broker cannot be asked to trade, and why."""

    line: Line
    reason: str


def _lists_none(fields: list[str], number: str) -> bool:
    """Whether a message is the gateway's notice (by its table): no listing."""
    return (
        fields[0] == paper.NEWS
        and fields[2] == number
        and len(fields) > 4
        and paper.ANSWERS.get(fields[3]) is paper.Kind.NO_LISTING
    )


def _contracts(wire: BinaryIO, send: paper.Send, number: str, line: Line) -> list[list[str]] | str:
    """Every contract the broker lists under the line's name and currency, as it sent them;
    or its own words when it says it lists none."""
    #: from the instrument master: the venue's exchange to ask under, the currency and the
    #: ISIN, so the broker is never left to guess the line from its symbol
    primary = PRIMARY[line.venue]
    kind, isin = ("ISIN", line.isin) if line.isin else ("", "")
    #: with an ISIN the security type is left empty: the ISIN names the thing, the type may not
    asked = (
        number,
        0,
        name(line),
        "" if isin else "STK",
        "",
        "0.0",
        "",
        "",
        ROUTE,
        primary,
        line.currency,
    )
    send(paper.message(ASK_LINE, 8, *asked, "", "", 0, kind, isin, ""))
    found: list[list[str]] = []
    while True:
        fields = paper.receive(wire)
        if fields[:2] == [LISTED, number]:
            found.append(fields)
        elif fields[0] == LISTED_END and fields[2:] == [number]:
            return found
        elif _lists_none(fields, number):
            return fields[4]
        else:
            paper.other(fields)


def _steps(wire: BinaryIO, send: paper.Send, rule: str) -> tuple[tuple[Decimal, Decimal], ...]:
    """One of the broker's rules of price steps, asked by its number."""
    send(paper.message(ASK_STEPS, rule))
    fields = paper.receive(wire)
    while fields[:2] != [STEPS, rule]:
        paper.other(fields)
        fields = paper.receive(wire)
    if len(fields) < 3 or not _number(fields[2]) or len(fields) != 3 + 2 * int(fields[2]):
        raise ValueError(f"price steps of a shape the desk does not read: {fields}")
    prices = [Decimal(value) for value in fields[3:]]
    return tuple(zip(prices[::2], prices[1::2], strict=True))


def _rule(fields: list[str]) -> str:
    """The number of the rule of price steps where the desk's orders will go: the rules sit
    six from the end of a listing, one for each of the line's exchanges."""
    exchanges, rules = fields[16].split(","), fields[-6].split(",")
    if len(exchanges) == len(rules) and exchanges.count(ROUTE) == 1:
        rule = rules[exchanges.index(ROUTE)]
        if _number(rule):
            return rule
    raise ValueError(SHAPE.format(fields))


def _named(fields: list[str], line: Line) -> str:
    """The name to judge an answer by: the broker's symbol, or, for a line asked by its ISIN,
    the line's own name when the answer carries that ISIN (the broker may list it under another
    symbol: IDTL's real listing); another ISIN keeps the broker's symbol, so it is another thing."""
    pairs = fields[31 : 31 + 2 * int(fields[30])]
    return (
        name(line)
        if line.isin and ("ISIN", line.isin) in zip(pairs[::2], pairs[1::2], strict=True)
        else fields[2]
    )


def _listing(wire: BinaryIO, send: paper.Send, number: str, line: Line) -> Listing | Unlisted:
    found = _contracts(wire, send, number, line)
    if isinstance(found, str):
        return Unlisted(line, f"the broker says: {found}")
    if len(found) != 1:
        return Unlisted(line, f"the broker lists {len(found)} contracts under the name")
    fields = found[0]
    if len(fields) < 31 or not _number(fields[30]) or len(fields) != 40 + 2 * int(fields[30]):
        raise ValueError(SHAPE.format(fields))
    symbol, kind, currency, contract, magnifier, exchange = (
        fields[n] for n in (2, 3, 8, 12, 17, 20)
    )
    if (_named(fields, line), kind, currency) != (name(line), "STK", line.currency) or (
        exchange not in EXCHANGES[line.venue]
    ):
        return Unlisted(
            line, f"the broker's {symbol} ({kind}, in {currency}, on {exchange}) is another thing"
        )
    #: only a contract that is the desk's line is asked for its steps, or needs rules at all
    return Listing(line, contract, exchange, int(magnifier), _steps(wire, send, _rule(fields)))


def converse(
    wire: BinaryIO, send: paper.Send, lines: Iterable[Line], door: paper.Door | None = None
) -> dict[str, Listing | Unlisted]:
    """Ask over an open connection how the broker lists each line, one line at a time: the
    line, then the price steps where its orders will go."""
    paper.start(wire, send, door)
    return {
        line.symbol: _listing(wire, send, str(number), line) for number, line in enumerate(lines)
    }


def read(
    lines: Iterable[Line], door: paper.Door | None = None, within: float | None = None
) -> dict[str, Listing | Unlisted]:
    """Each line as the paper broker lists it now, by its symbol, asked as the door's client,
    within `within` seconds in all when the caller has less than the door's own (pattern 24)."""

    def talk(wire: BinaryIO, send: paper.Send) -> dict[str, Listing | Unlisted]:
        return converse(wire, send, lines, door)

    return paper.dial(talk if within is None else paper.Slow(talk, within))


KEPT = "listings"  #: the folder, under the desk's root, of the days' answers: one file a day


def _kept_row(listed: Listing | Unlisted) -> dict[str, object]:
    if isinstance(listed, Unlisted):
        return {"unlisted": listed.reason, "venue": listed.line.venue}
    steps = [[str(low), str(step)] for low, step in listed.steps]
    return {
        "contract": listed.contract,
        "exchange": listed.exchange,
        "magnifier": listed.magnifier,
        "steps": steps,
    }


def _kept_listing(line: Line, row: dict[str, Any]) -> Listing | Unlisted:
    """One kept row as a typed listing; a listing the desk cannot trust is that line's own
    named fault (Unlisted, the refusal's words), never an end to every line's reading."""
    if "unlisted" in row:
        return Unlisted(line, row["unlisted"])
    steps = tuple((Decimal(low), Decimal(step)) for low, step in row["steps"])
    try:
        return Listing(line, row["contract"], row["exchange"], row["magnifier"], steps)
    except ValueError as untrusted:
        return Unlisted(line, str(untrusted))


def _load(
    path: Path, lines: tuple[Line, ...]
) -> tuple[dict[str, dict[str, Any]], dict[str, Listing | Unlisted]]:
    """A day's kept rows, whole, and the wanted lines among them as typed listings, checked on
    entry (a Listing refuses what the desk cannot trust); a line not kept, or kept for another
    venue's line of the same symbol, is simply absent."""
    if not path.exists():
        return {}, {}
    try:
        rows: dict[str, dict[str, Any]] = json.loads(path.read_text(encoding="utf-8"))
        return rows, {
            line.symbol: _kept_listing(line, rows[line.symbol])
            for line in lines
            if line.symbol in rows
            and rows[line.symbol].get("venue", line.venue) == line.venue
            and rows[line.symbol].get("exchange") in {None, *EXCHANGES[line.venue]}
        }
    except (KeyError, TypeError, ValueError, ArithmeticError) as fault:
        raise ValueError(f"{path}: a kept listing the desk cannot read: {fault!r}") from fault


def kept(
    root: Path,
    now: datetime,
    lines: Iterable[Line],
    door: paper.Door | None = None,
    within: float | None = None,
) -> dict[str, Listing | Unlisted]:
    """Each line as the broker lists it, asked of the broker once for the UTC day of now and
    kept in the desk's root, a row a line: a job is served the rows it wants and the broker is
    asked only for the lines the day's file lacks, merged in. A reading that fails keeps
    nothing, so the next step asks again."""
    wanted = tuple(lines)
    path = root / KEPT / f"{now.astimezone(UTC).date()}.json"
    rows, known = _load(path, wanted)
    lacking = tuple(line for line in wanted if line.symbol not in known)
    if not lacking:
        return known
    asked = wanted if not known else lacking
    answer = read(asked, door) if within is None else read(asked, door, within)
    rows.update({k: _kept_row(v) for k, v in answer.items()})
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, name = tempfile.mkstemp(suffix=".tmp", prefix=f"{path.stem}-", dir=path.parent)
    with os.fdopen(handle, "w", encoding="utf-8") as written:
        written.write(json.dumps(rows))
    Path(name).replace(path)
    return known | answer


def units(root: Path, day: date, lines: tuple[Line, ...]) -> dict[str, int]:
    """The unit the broker prices each line in, by its symbol, read off the answers kept in the
    desk's root and never asked: a line's newest listing kept on or before the day. A currency
    with one unit needs none; a line no such day lists is absent, for its unit is not known."""
    known = {x.symbol: UNITS[x.currency][0] for x in lines if len(UNITS[x.currency]) == 1}
    for path in sorted((root / KEPT).glob("*.json"), reverse=True):
        lacking = tuple(x for x in lines if x.symbol not in known)
        if lacking and path.stem <= str(day):
            listed = _load(path, lacking)[1]
            known |= {s: x.magnifier for s, x in listed.items() if isinstance(x, Listing)}
    return known
