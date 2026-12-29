"""history - THE ONE CLIENT FOR THE BROKER'S HISTORICAL BARS: a line's daily bars, asked of IB
Gateway's paper port through the desk's one door (desk/paper.py), read-only, as its own client
(CLIENT), the store's FIRST source (his ruling of 16 November 2026: IBKR, then the archive, then
the old Stooq downloads). It asks one question at a time (`gather`: lines side by side). IBKR's
limit of 60 asks in ten minutes binds only bars of 30 seconds and under, and every size kept here
is a minute or more, so asks go as fast as the broker answers; only where it says pacing does the
pull wait PACING seconds. It asks never inside a desk round. A line the broker will not give is
Refused, with the broker's own words, for the store to judge."""

from __future__ import annotations

import time
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_HALF_EVEN, Decimal
from pathlib import Path
from typing import Any, BinaryIO, TypeVar, cast

from desk import conformance_tape, listing, paper
from desk.lines import POUND, Line
from desk.rollup import Candle
from desk.spans import FIVE, SPANS, Five, Timed
from desk.store import Answer, Bar, Refused

GATEWAY_AWAY = "the broker was not asked"  #: its refusal while it cannot be asked at all
HISTORY_SILENCE = "no 1d bars heard in"  #: its refusal of a line the gateway never answered
CLIENT = 225  #: the history reader's own client id at the gateway (never 222 or 223)
#: Seconds an ask waits for the broker's bars: VUAG's came whole after 30.1 s (12 Dec, paper
#: gateway), the 30.3 s measured and half again; no socket step of a history talk is shorter.
ANSWER_SECONDS = 45
PACING = 11.0  #: seconds the pull slows after the broker says pacing (its small-bar limit)
ASK, BARS, NEWS, ID = 20, "17", "4", 9001
HEAD_ASK, HEAD, HEAD_DONE = 87, "88", 90  #: a line's first bar: the question, answer, its close
#: A bar's fields in the answer: its day, open, high, low, close, volume, the average and a count.
WIDTH = 8
#: The pound in dollars: forex pair (GBP.USD at IDEALPRO), midpoint; no trades, volume -1 as none.
CASH = (0, "GBP", "CASH", "", 0, "", "", "IDEALPRO", "", "USD")
#: The timeframes the database keeps, each with IBKR's bar size; the gateway serves all of them.
SIZES = {
    "1m": "1 min", "2m": "2 mins", "5m": "5 mins", "10m": "10 mins", "15m": "15 mins",
    "30m": "30 mins", "1h": "1 hour", "4h": "4 hours", "1d": "1 day", "1wk": "1 week",
}  # fmt: skip
#: The timeframes a pull asks the broker for. 1h, 4h and weekly bars start on the venue's session
#: (a US hour at :30 UTC), off the store's marks, which the writer refuses: rolled up locally, not
#: asked (his ruling of 16 November).
PULLED = tuple(frame for frame in SIZES if frame not in ("1h", "4h", "1wk"))
#: Days back one ask goes, per timeframe: the longest span IBKR gives in one ask for its bar size
#: (1 min: a day; 2 mins: 2; 5 to 15 mins: a week; 30 mins to 4 hours: a month; daily: a year).
REACH = {
    "1m": 1, "2m": 2, "5m": 7, "10m": 7, "15m": 7,
    "30m": 30, "1h": 30, "4h": 30, "1d": 365, "1wk": 365,
}  # fmt: skip
#: Pages a pull of every polled line walks back, each REACH days before the next, stopping at the
#: first the broker gives nothing for or refuses. Years of 5m and 1m bars: `history_write.deep`.
PAGES = {
    "1m": 30, "2m": 90, "5m": 26, "10m": 26, "15m": 26,
    "30m": 25, "1h": 25, "4h": 25, "1d": 20, "1wk": 20,
}  # fmt: skip

#: Days back one deep page goes: IBKR answered a month of five-minute and a week of one-minute bars
#: in seconds, from 2006 and 2016 (12 Dec, paper gateway).
DEEP_REACH = {"5m": 30, "1m": 7, "1d": 7}  # a day's: a recent price (the paper lines)

#: What an ask gives: a day's bars for the daily and weekly, candles (with their time) for the rest.
Got = Answer | tuple[Candle, ...]
DAILY = ("1d", "1wk")
B = TypeVar("B", Bar, Candle)  #: a bar of either kind


class Busy(Exception):
    """A desk round runs: the broker's history is not asked, and nothing was sent."""


Wait = Callable[[float], object]  #: what lets time pass between asks


def _contract(line: Line) -> tuple[object, ...]:
    """The line as every history question names it: the broker's spelling, a share or fund
    under its venue's board and currency; the pound as its forex pair."""
    if line == POUND:
        return CASH
    primary = listing.PRIMARY[line.venue]
    return (0, listing.name(line), "STK", "", 0, "", "", "SMART", primary, line.currency)


def first(wire: BinaryIO, send: paper.Send, line: Line) -> date | Refused:
    """The day of the broker's first bar of a line's trades, over an open conversation, or its
    words for refusing. No page before it holds a bar, and the broker answers a page wholly
    before it with silence, never its 162 (O75, 28 Nov: FERG, DATA, POLN, SUPN, PNN)."""
    return first_of(wire, send, _contract(line), "TRADES")


def first_of(
    wire: BinaryIO, send: paper.Send, contract: tuple[object, ...], what: str
) -> date | Refused:
    """The day of the broker's first bar of any contract, a line's or not (an index, a future,
    a currency pair), of what it shows (TRADES, or a pair's MIDPOINT), or its words."""
    send(paper.message(HEAD_ASK, ID, *contract, "", "", 0, 1, what, 2))
    while True:
        fields = paper.receive(wire)
        if fields[0] == HEAD and fields[1] == str(ID):
            if len(fields) != 3 or not fields[2].isdigit():
                raise ValueError(
                    f"the broker's first bar of a shape the desk cannot read: {fields}"
                )
            send(paper.message(HEAD_DONE, ID))  # answered: closed, or the next is a duplicate
            return datetime.fromtimestamp(int(fields[2]), UTC).date()
        if fields[0] == NEWS and fields[2] == str(ID):
            return Refused(f"the broker's {fields[3]}: {fields[4]}")
        paper.other(fields)


def firsts(lines: Sequence[Line], now: datetime, door: paper.Door) -> dict[str, date]:
    """Each line's first bar at the broker, by symbol, asked on one conversation as the door's
    client; a line it refuses has none known, so its pages are asked as any other's. Not
    asked in a desk round: it raises Busy, and nothing is sent."""
    if not quiet(now):
        raise Busy(_busy())

    def talk(wire: BinaryIO, send: paper.Send) -> dict[str, date]:
        paper.start(wire, send, door)
        got = {line.symbol: first(wire, send, line) for line in lines}
        return {symbol: day for symbol, day in got.items() if isinstance(day, date)}

    return paper.dial(paper.Slow(talk, ANSWER_SECONDS * (len(lines) + 1)), ANSWER_SECONDS)


def request(
    line: Line, day: date, since: date, timeframe: str = "1d", ident: int = ID, what: str = ""
) -> bytes:
    """The ask for a line's daily bars from since to the end of the day before day (every bar
    of a session still open, or not yet begun, is left out), of the trades (the pound's: a
    forex pair's midpoint), in the line's own currency, in the bars of the
    timeframe (daily unless said), their times as epoch seconds for an intraday one. A year or
    more is asked in whole years. A timeframe the database does not keep is a KeyError.
    It carries its own request id (ident); what names the broker's bid and ask instead."""
    shown = what or ("MIDPOINT" if line == POUND else "TRADES")
    return _page(_contract(line), shown, day, since, timeframe, ident)


def _page(
    contract: tuple[object, ...], what: str, day: date, since: date, timeframe: str, ident: int
) -> bytes:
    """The ask `request` makes, for any contract and what it shows."""
    span = (day - since).days
    length = f"{span} D" if span <= 365 else f"{span // 365 + 1} Y"
    end = f"{day:%Y%m%d} 00:00:00 UTC"
    return paper.message(
        ASK,
        ident,
        *contract,
        "",
        "",
        0,
        end,
        SIZES[timeframe],
        length,
        1,
        what,
        1 if timeframe in DAILY else 2,
        0,
        "",
    )


def _volume(text: str, fields: list[str]) -> int:
    """A bar's volume in whole shares: the broker's -1 (no trades counted, the pound's) is none,
    and a decimal (shares traded in parts) the nearest whole share, half to even; any other text
    is refused, the message named."""
    if text == "-1":
        return 0
    return int(paper.number(text, fields).to_integral_value(ROUND_HALF_EVEN))


def _bars(fields: list[str], day: date, since: date) -> tuple[Bar, ...]:
    """The bars of an answer of the broker's, those from since and before day."""
    body = fields[5:]
    if len(fields) < 5 or not fields[4].isdigit() or len(body) != int(fields[4]) * WIDTH:
        raise ValueError(f"the broker's bars of a shape the desk does not read: {fields}")
    found = []
    for at in range(0, len(body), WIDTH):
        stamp, *given, volume = body[at : at + 6]
        if len(stamp) != len("20261112"):
            raise NotImplementedError(
                f"a bar that carries its time ({stamp}): Bar holds a day only"
            )
        taken = date(int(stamp[:4]), int(stamp[4:6]), int(stamp[6:8]))
        if since <= taken < day:
            o, h, low, c = (paper.number(p, fields) for p in given)
            found.append(Bar(taken, o, h, low, c, _volume(volume, fields)))
    return tuple(found)


def _candles(fields: list[str], day: date, since: date) -> tuple[Candle, ...]:
    """The candles of an intraday answer, each time in epoch seconds, from since and before day;
    each is named for its source, ibkr."""
    body = fields[5:]
    if len(fields) < 5 or not fields[4].isdigit() or len(body) != int(fields[4]) * WIDTH:
        raise ValueError(f"the broker's bars of a shape the desk does not read: {fields}")
    found = []
    for at in range(0, len(body), WIDTH):
        stamp, *given, volume = body[at : at + 6]
        if not stamp.isdigit():
            raise ValueError(f"a bar time that is no epoch seconds ({stamp}): {fields}")
        start = datetime.fromtimestamp(int(stamp), UTC)
        if since <= start.date() < day:
            o, h, low, c = (paper.number(p, fields) for p in given)
            found.append(Candle(start, o, h, low, c, _volume(volume, fields), "ibkr"))
    return tuple(found)


class Unheard(TimeoutError):
    """An ask that heard no bars and no refusal within its own wait: that line's fault, named."""


Clock = Callable[[], float]  #: the seconds that pass while an ask is read


def ask(
    wire: BinaryIO,
    send: paper.Send,
    line: Line,
    day: date,
    since: date,
    timeframe: str = "1d",
    clock: Clock = time.monotonic,
) -> Got:
    """One line's bars of a timeframe (daily unless said) over an open conversation, or the
    broker's words for refusing. The ask holds ONE deadline, ANSWER_SECONDS, over its whole read:
    feed news let by never restarts it (O370, a broken farm's news kept the keeper reading till it
    was killed), and past it, or a gateway silent past the socket's wait, it is Unheard, the line
    named; the conversation is then asked nothing more."""
    send(request(line, day, since, timeframe))
    fields = _answered(wire, f"{line.symbol}: no {timeframe} bars", clock)
    if isinstance(fields, Refused):
        return fields
    return (_bars if timeframe in DAILY else _candles)(fields, day, since)


def _answered(wire: BinaryIO, unheard: str, clock: Clock) -> list[str] | Refused:
    """The fields of the bars answering the ask just sent, or the broker's words for refusing,
    under `ask`'s one deadline."""
    end = clock() + ANSWER_SECONDS
    unheard = f"{unheard} heard in {ANSWER_SECONDS} s of asking"
    while True:
        try:
            fields = paper.receive(wire)
        except TimeoutError as silent:
            raise Unheard(unheard) from silent
        if fields[0] == BARS and fields[1] == str(ID):
            return fields
        if fields[0] == NEWS and fields[2] == str(ID):
            return Refused(f"the broker's {fields[3]}: {fields[4]}")
        paper.other(fields)  # news of the feeds is let by; any other stops the read
        if clock() > end:
            raise Unheard(unheard)


def week(
    wire: BinaryIO,
    send: paper.Send,
    contract: tuple[object, ...],
    what: str,
    day: date,
    timeframe: str,
) -> int | Refused:
    """How many intraday bars of a timeframe the broker gives any contract in the week before a
    day: whether it reaches so far back, asked without fetching its history (RB-1035)."""
    since = day - timedelta(days=DEEP_REACH["1m"])
    send(_page(contract, what, day, since, timeframe, ID))
    fields = _answered(wire, f"{contract[1]}: no {timeframe} bars", time.monotonic)
    return fields if isinstance(fields, Refused) else len(_candles(fields, day, since))


def slowed(got: Got, wait: Wait) -> None:
    """Slow the pull by PACING seconds when, and only when, the broker's refusal says pacing."""
    if isinstance(got, Refused) and "pacing" in got.reason.lower():
        wait(PACING)


def _busy() -> str:
    """The refusal's words, the round hours read from the one list of them."""
    hours = ", ".join(f"{a:%H:%M}-{b:%H:%M}" for a, b in conformance_tape.ROUNDS)
    return f"a desk round runs ({hours} UK): history is not asked now"


def quiet(now: datetime) -> bool:
    """Whether no desk round runs at the moment: the account is the desk's then."""
    return not conformance_tape.round_at(now, 0)


def _read(line: Line, fields: list[str], day: date, since: date) -> Answer:
    """A line's bars of an answer; one the desk cannot read refuses that line alone."""
    try:
        return _bars(fields, day, since)
    except ValueError as fault:
        return Refused(f"{line.symbol}: the broker's answer cannot be read: {fault}")


def unreached(answer: Answer) -> bool:
    """Whether an answer says nothing of the line: the broker not asked, or not heard."""
    if not isinstance(answer, Refused):
        return False
    return answer.reason.startswith(GATEWAY_AWAY) or HISTORY_SILENCE in answer.reason


def gather(
    lines: Sequence[Line],
    day: date,
    since: date,
    now: datetime,
    wait: Wait = time.sleep,
    clock: Clock = time.monotonic,
) -> dict[Line, Answer]:
    """Each line's daily bars before day, from since: the lines asked side by side on one
    connection, each under its own request id, the answers read by id until all are in or ONE
    ANSWER_SECONDS is spent; slowed only where the broker says pacing. A line unheard is refused
    by name and costs no other line its answer. In a desk round it raises Busy, nothing sent."""
    if not quiet(now):
        raise Busy(_busy())
    door = paper.Door(CLIENT)  #: the history reader's own door, passed down

    def talk(wire: BinaryIO, send: paper.Send) -> dict[Line, Answer]:
        paper.start(wire, send, door)
        asked = {str(ID + at): line for at, line in enumerate(lines)}
        for ident, line in zip(asked, lines, strict=True):
            send(request(line, day, since, ident=int(ident)))
        end = clock() + ANSWER_SECONDS
        answers: dict[Line, Answer] = {}
        while len(answers) < len(lines) and clock() <= end:
            try:
                fields = paper.receive(wire)
            except TimeoutError:  # reason: a silent gateway leaves the rest unheard, named below
                break
            if fields[0] == BARS and fields[1] in asked:
                line = asked[fields[1]]
                got = _read(line, fields, day, since)
            elif fields[0] == NEWS and fields[2] in asked:
                line, got = asked[fields[2]], Refused(f"the broker's {fields[3]}: {fields[4]}")
            else:
                paper.other(fields)  # news of the feeds is let by; any other stops the read
                continue
            slowed(got, wait)
            answers[line] = got
        silent = f"{HISTORY_SILENCE} {ANSWER_SECONDS} s of asking"
        return {line: answers.get(line, Refused(f"{line.symbol}: {silent}")) for line in lines}

    return paper.dial(paper.Slow(talk, ANSWER_SECONDS))


#: The most lines one call asks the broker for: inside the keeper's four minutes.
MOST = 12


RECENT = timedelta(days=30)  #: how far back the broker's daily bars are asked to join the archive's


def scaled(one: B, magnifier: int) -> B:
    """One bar of the broker's, its prices turned from its unit (100 is pence) into the line's
    currency."""
    unit = Decimal(magnifier)
    return replace(
        one, open=one.open / unit, high=one.high / unit, low=one.low / unit, close=one.close / unit
    )


def in_currency(answer: Answer, magnifier: int) -> Answer:
    """THE ONE HOME OF THE UNIT RULE: the broker's bars with their prices turned from its unit
    into the line's currency, once, on entry (`scaled`); a refusal is passed on."""
    if isinstance(answer, Refused):
        return answer
    return [scaled(b, magnifier) for b in answer]


def _listed(
    home: Path, now: datetime, lines: tuple[Line, ...], door: paper.Door
) -> dict[Line, listing.Listing | listing.Unlisted]:
    """The lines as the broker lists them, asked a venue at a time (the two share symbols). A
    listing the desk cannot read is that line's own fault, named: its venue's others are asked
    again one at a time (pattern 20: one line stops no other)."""
    out: dict[Line, listing.Listing | listing.Unlisted] = {}
    for venue in sorted({x.venue for x in lines}):
        ours = tuple(x for x in lines if x.venue == venue)
        try:
            got = listing.kept(home, now, ours, door)
        except ValueError as fault:
            if len(ours) > 1:
                for one in ours:
                    out |= _listed(home, now, (one,), door)
                continue
            why = f"{ours[0].symbol}: the broker's listing cannot be read: {fault}"
            got = {ours[0].symbol: listing.Unlisted(ours[0], why)}
        out |= {x: got[x.symbol] for x in ours if x.symbol in got}
    return out


def priced(
    home: Path, now: datetime, answers: Mapping[Line, Answer], door: paper.Door
) -> dict[Line, Answer]:
    """Each line's answer in the line's currency, by the unit the broker lists the line in today,
    every line asked looked up, polled or not (RB-1181). A refusal stays in the broker's words; a
    line the broker does not list is Refused, in its words."""
    heard = tuple(line for line, answer in answers.items() if not isinstance(answer, Refused))
    listed = _listed(home, now, heard, door)
    out: dict[Line, Answer] = {}
    for line, answer in answers.items():
        if isinstance(answer, Refused):
            out[line] = answer
            continue
        one = listed.get(line)
        if one is None:
            out[line] = Refused(f"{line.symbol}: its unit is unknown")
            continue
        out[line] = (
            Refused(one.reason)
            if isinstance(one, listing.Unlisted)
            else in_currency(answer, one.magnifier)
        )
    return out


def daily(
    now: datetime, home: Path, wait: Wait = time.sleep, clock: Clock = time.monotonic
) -> Callable[[Sequence[Line], date], dict[Line, Answer]]:
    """THE KEEPER'S BROKER: the daily bars before a day of the lines (at most MOST) the archive
    lacks, over one conversation, in each line's currency (the desk's root: home, always given).
    A broker that cannot be asked (a desk round, no gateway) gives each line a Refused, so the
    line is judged on the archive alone and, if that too lacks it, is parked and named. The
    desk's rounds are judged at each call, by the clock since this was made: a night's job asks
    for hours."""
    began = clock()

    def ask_all(lines: Sequence[Line], day: date) -> dict[Line, Answer]:
        at = now + timedelta(seconds=clock() - began)
        try:
            got = gather(lines[:MOST], day, day - RECENT, at, wait)
            return priced(home, at, got, paper.Door(CLIENT))
        except ValueError as err:  # reason: an unreadable conversation costs its own lines only
            return {line: Refused(f"the broker's answer cannot be read: {err}") for line in lines}
        except (Busy, OSError) as err:
            return {line: Refused(f"{GATEWAY_AWAY}: {err}") for line in lines}

    return ask_all


Ask = tuple[Line, str]  #: one line in one timeframe: the unit the pull plans, paces and resumes by


def plan(lines: Sequence[Line], done: Collection[Ask]) -> list[Ask]:
    """Every ask of every line in every timeframe the database keeps that is not yet done, in a
    fixed order, so a pull stopped anywhere takes up where it left off and fills only the gaps."""
    return [(line, frame) for line in lines for frame in PULLED if (line, frame) not in done]


def pull(
    asks: Sequence[Ask],
    fetch: Callable[[Line, str], Got],
    keep: Callable[[Line, str, Got], object],
    limit: int | None = None,
    open_now: Callable[[], bool] = lambda: True,
    ends: float | None = None,
    clock: Clock = time.monotonic,
) -> int:
    """Make the asks one at a time, as fast as the broker answers (`back` slows where it says
    pacing), each answer given to keep as it comes (the caller notes it done), stopping after limit
    asks, when open_now says no (a desk round has begun) or once `clock` reaches the job's
    deadline `ends`. Returns how many asks were made; those not made are what plan gives again."""
    made = 0
    for line, frame in asks:
        if made == limit or not open_now() or (ends is not None and clock() >= ends):
            break
        keep(line, frame, fetch(line, frame))
        made += 1
    return made


def back(wire: BinaryIO, send: paper.Send, line: Line, frame: str, day: date, wait: Wait) -> Got:
    """One line's bars of a timeframe as far back as the broker gives: PAGES pages of REACH days,
    each before the last, slowed where the broker says pacing. The first page refused is the
    answer; a later page refused or empty ends the walk, the pages already had kept."""
    found: list[Bar | Candle] = []
    for page in range(PAGES[frame]):
        end = day - timedelta(REACH[frame] * page)
        got = ask(wire, send, line, end, end - timedelta(REACH[frame]), frame)
        slowed(got, wait)
        if not isinstance(got, tuple) and not found:
            return got
        if not isinstance(got, tuple) or not got:
            break
        found.extend(got)
    return cast(Got, tuple(found))


def page(line: Line, frame: str, end: date, at: datetime, wait: Wait = time.sleep) -> Got:
    """One deep page: the line's bars of a frame in the DEEP_REACH days before end, over a
    conversation of its own that ends at ANSWER_SECONDS whatever the broker says.
    Not asked in a desk round at the moment `at` (Busy, nothing sent); unheard is a TimeoutError."""
    if not quiet(at):
        raise Busy(_busy())
    door = paper.Door(CLIENT)

    def talk(wire: BinaryIO, send: paper.Send) -> Got:
        paper.start(wire, send, door)
        got = ask(wire, send, line, end, end - timedelta(DEEP_REACH[frame]), frame)
        slowed(got, wait)
        return got

    return paper.dial(paper.Slow(talk, ANSWER_SECONDS))


def run(
    asks: Sequence[Ask],
    keep: Callable[[Line, str, Got], object],
    day: date,
    now: datetime,
    wait: Wait = time.sleep,
    limit: int | None = None,
    clock: Clock = time.monotonic,
    ends: float | None = None,
) -> int:
    """The pull over the broker's own conversation, as the history reader, each ask going
    back as far as the broker gives (PAGES); not in a desk round (Busy, nothing sent); ends once
    its own clock reaches one. Returns how many asks were made. Bars reach keep in the broker's
    unit (pence for London): `history_write.keeper` turns them into the line's currency, once."""
    if not quiet(now):
        raise Busy(_busy())
    door = paper.Door(CLIENT)
    began = clock()

    def talk(wire: BinaryIO, send: paper.Send) -> int:
        paper.start(wire, send, door)

        def fetch(line: Line, frame: str) -> Got:
            return back(wire, send, line, frame, day, wait)

        def open_now() -> bool:
            return quiet(now + timedelta(seconds=clock() - began))

        return pull(asks, fetch, keep, limit, open_now, ends, clock)

    return paper.dial(paper.Slow(talk, paper.FILL_SECONDS + paper.SECONDS))


def recent(
    now: datetime, home: Path, wait: Wait = time.sleep, clock: Clock = time.monotonic
) -> Callable[[Line, str], Sequence[Five | Timed] | Refused]:
    """THE MONITOR'S BROKER: one line's finished bars of a pulled intraday span (the last REACH
    days, a bar still forming left out), in the line's currency, as the writer takes them. A span
    the broker is not asked for (an hour or more, rolled up locally), a desk round (judged at each
    ask, by the clock since this was made), or no gateway is a Refused, so the archive is tried."""
    began = clock()

    def pull(line: Line, span: str) -> Sequence[Five | Timed] | Refused:
        if span not in PULLED or span in DAILY:
            return Refused(
                f"the broker is not asked for {span} bars here: they are rolled up", holds_none=True
            )
        door, day = paper.Door(CLIENT), now.date() + timedelta(1)

        def talk(wire: BinaryIO, send: paper.Send) -> Got:
            paper.start(wire, send, door)
            got = ask(wire, send, line, day, day - timedelta(REACH[span]), span)
            slowed(got, wait)
            return got

        try:
            if not quiet(now + timedelta(seconds=clock() - began)):
                raise Busy(_busy())
            got = paper.dial(paper.Slow(talk, ANSWER_SECONDS))
            one = listing.kept(home, now, (line,), door).get(line.symbol)
        except (Busy, OSError) as err:
            return Refused(f"the broker was not asked: {err}")
        if isinstance(got, Refused):
            return got
        if one is None or isinstance(one, listing.Unlisted):
            return Refused(
                getattr(one, "reason", f"{line.symbol}: its unit is unknown"), holds_none=True
            )
        step = timedelta(seconds=SPANS[FIVE if span == "5m" else span].seconds)
        done = [scaled(c, one.magnifier) for c in cast(tuple[Candle, ...], got)]
        return [
            Five(c.start, c.open, c.high, c.low, c.close, c.volume)
            if span == "5m"
            else Timed(span, c.start, c.open, c.high, c.low, c.close, c.volume)
            for c in done
            if c.start + step <= now
        ]

    return pull


Quote = tuple[
    datetime, Decimal, Decimal
]  #: one minute: its start, the bid (open) and the ask (close)
WEEK = 7  #: days one ask of the minutes' bids and asks goes back


def _quote_rows(fields: list[str], since: date, day: date) -> tuple[Quote, ...]:
    """The minutes of an answer of bids and asks, from since and before day: the bar's open is
    the minute's bid and its close its ask."""
    body = fields[5:]
    if len(fields) < 5 or not fields[4].isdigit() or len(body) != int(fields[4]) * WIDTH:
        raise ValueError(f"the broker's quotes of a shape the desk does not read: {fields}")
    found = []
    for at in range(0, len(body), WIDTH):
        stamp, bid, _, _, ask = body[at : at + 5]
        if not stamp.isdigit():
            raise ValueError(f"a quote time that is no epoch seconds ({stamp}): {fields}")
        start = datetime.fromtimestamp(int(stamp), UTC)
        if since <= start.date() < day:
            found.append((start, paper.number(bid, fields), paper.number(ask, fields)))
    return tuple(found)


def quotes(asks: Sequence[tuple[Line, date]], now: datetime) -> dict[tuple[Line, date], Any]:
    """Each line's bid and ask of every minute of the week before its day, read-only, over one
    conversation as the history reader, one ask at a time; a line the broker refuses or does not
    answer is Refused in its words and costs no other its answer. Nothing is written to the
    price store. Not asked in a desk round: it raises Busy, and nothing is sent."""
    if not quiet(now):
        raise Busy(_busy())
    door = paper.Door(CLIENT)

    def talk(wire: BinaryIO, send: paper.Send) -> dict[tuple[Line, date], Any]:
        paper.start(wire, send, door)
        out: dict[tuple[Line, date], Any] = {}
        silent: TimeoutError | None = None
        for at, (line, day) in enumerate(asks):
            if silent is not None:  # a late answer must never be read as the next line's
                out[(line, day)] = Refused(f"{line.symbol}: not asked, the gateway fell silent")
                continue
            since = day - timedelta(WEEK)
            send(request(line, day, since, "1m", ID + at, "BID_ASK"))
            try:
                out[(line, day)] = _heard(wire, since, day, ID + at)
            except TimeoutError as err:
                silent = err
                out[(line, day)] = Refused(f"{line.symbol}: no quotes heard: {err}")
        return out

    return paper.dial(paper.Slow(talk, ANSWER_SECONDS * (len(asks) + 1)))


def _heard(wire: BinaryIO, since: date, day: date, ident: int) -> tuple[Quote, ...] | Refused:
    """The answer to the one ask of quotes in flight: its minutes, or the broker's refusal."""
    while True:
        fields = paper.receive(wire)
        if fields[0] == BARS and fields[1] == str(ident):
            return _quote_rows(fields, since, day)
        if fields[0] == NEWS and fields[2] == str(ident) and len(fields) >= 5:
            return Refused(f"the broker's {fields[3]}: {fields[4]}")
        paper.other(fields)
