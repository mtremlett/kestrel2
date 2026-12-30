"""universe_broker - THE RESEARCH NIGHT'S BROKER PASS (RB-1181, O901): each share's and fund's
daily bars asked of the paper broker before the free archive, history.MOST a conversation; which
judged bars are truly the broker's, and only those written as its own. The pass is bounded, so a
silent gateway never uses up the night, and what it did not reach is asked once more."""

from __future__ import annotations

import contextlib
import itertools
import sys
import time
from collections.abc import Callable, Iterable, Iterator, Sequence
from datetime import date, timedelta
from pathlib import Path

from desk import bars, fallbacks, history, store, venues
from desk.bars import Source
from desk.lines import LINES, STUDIED, Line
from desk.store import Bar, Parked, Refused
from lab.universe_parts import BROAD

Broker = Callable[[Sequence[Line], date], dict[Line, store.Answer]]  #: history.daily's shape
Top = dict[Line, store.Answer]  #: the broker's answer for each line it was asked
Ask = Callable[[Line, date], tuple[Bar, ...]]  #: the free archive's ask of one line
COUNT_EVERY = 300  #: seconds between counts, so a line of under five minutes leaves no gap of ten
SILENT_RUN = 3  #: conversations running that reach nothing, after which the pass stops asking
ASK_SECONDS = (
    3600  #: the longest a night asks, both passes: of its six hours the archive needs five
)
#: The lines the tickets and the desk's rules read: its own, those it studies for him, and the
#: ten broad funds with their London twins.
TICKET_LINES = {(ln.symbol, ln.venue) for ln in (*LINES, *STUDIED)} | {
    key for us, london in BROAD.values() for key in ((us, "US"), (london, "LSE"))
}


def tickets(lines: Iterable[Line]) -> list[Line]:
    """Those of the night's lines the tickets and the desk's rules read."""
    return [ln for ln in lines if (ln.symbol, ln.venue) in TICKET_LINES]


def say(words: str) -> None:
    """One line of the night's log, out at once."""
    sys.stdout.write(words + chr(10))
    sys.stdout.flush()


def stage(name: str) -> None:
    """Name a stage of the night as it begins."""
    say(f"night stage: {name}")


@contextlib.contextmanager
def staged(name: str, total: int) -> Iterator[Callable[[], None]]:
    """A counted stage of the night: named as it begins, its seconds said at its end. It yields
    what to call as each line finishes: the count is said at its last line and in between."""
    say(f"night: {name} begins")
    began = last = time.monotonic()
    done = 0

    def one() -> None:
        nonlocal done, last
        done += 1
        now = time.monotonic()
        if done == total or now - last >= COUNT_EVERY:
            say(f"night: {name}: {done} of {total} lines done")
            last = now

    yield one
    say(f"night: {name} took {round(time.monotonic() - began)} s")


@contextlib.contextmanager
def asking(
    name: str, total: int, ask: Callable[..., tuple[Bar, ...]]
) -> Iterator[Callable[..., tuple[Bar, ...]]]:
    """A counted stage in which a line is done once its ask ends, answered or refused."""
    with staged(name, total) as one:

        def counting(*args: object, **more: object) -> tuple[Bar, ...]:
            try:
                return ask(*args, **more)
            finally:
                one()

        yield counting


def counted(lines: Iterable[Line], total: int, ask: Ask) -> tuple[Iterator[Line], Ask]:
    """The lines and the ask to refresh them with: a counted stage, and at its end the minutes
    that went on the ask."""
    spent = [0.0]

    def timed(line: Line, day: date) -> tuple[Bar, ...]:
        began = time.monotonic()
        try:
            return ask(line, day)
        finally:  # a refused ask took its time too
            spent[0] += time.monotonic() - began

    def each() -> Iterator[Line]:
        with staged("refresh", total) as one:
            for line in lines:
                yield line  # the caller has kept it when the next is asked for
                one()
        say(f"night: refresh asked the archive for {round(spent[0] / 60)} min")

    return each(), timed


def asked(
    day: date,
    lines: Iterable[Line],
    broker: Broker,
    clock: Callable[[], float] = time.monotonic,
    seconds: float = ASK_SECONDS,
) -> Top:
    """The broker's daily bars before day of each line of the night, one venue at a time. The copies
    with dividends in are the archive's (the indexes and currencies are kept apart). A line given up
    on is refused as not reached, so it is asked again and its reason is on record. After each
    conversation the log says how many of this asking's lines are done."""
    want = sorted(
        (x for x in lines if not x.adjusted),
        key=lambda x: x.venue,
    )
    batches = [
        lot[at : at + history.MOST]
        for _, venue in itertools.groupby(want, key=lambda x: x.venue)
        for lot in [list(venue)]
        for at in range(0, len(lot), history.MOST)
    ]
    got: Top = {}
    silent, done, began = 0, 0, clock()
    for batch in batches:
        why = "it fell silent" if silent >= SILENT_RUN else ""
        why = why or ("the night's asking time was spent" if clock() - began >= seconds else "")
        if why:
            got |= {x: Refused(f"{history.GATEWAY_AWAY}: {why}") for x in batch}
            continue
        answers = broker(batch, day)
        if all(history.unreached(a) for a in answers.values()):
            silent += 1
            answers = {x: Refused(f"{history.GATEWAY_AWAY}: {_why(a)}") for x, a in answers.items()}
        else:
            silent = 0
        got |= answers
        done += len(batch)
        say(f"broker: {done} of {len(want)} lines asked")
    return got


def tickets_first(
    path: Path,
    day: date,
    lines: Sequence[Line],
    ask: Callable[[Sequence[Line]], object],
    parked: set[Line],
    copies: Callable[[Sequence[Line]], set[tuple[str, str]]],
) -> Iterator[Line]:
    """The night's lines, the tickets' own first: they are asked of the broker alone, and once the
    caller has kept each (filling parked) their copies with dividends in are refreshed (`copies`,
    giving the lines whose copy was not kept) and how many are final is said, before any other is
    asked, and the whole minutes since this call, made as the night starts."""
    began = time.monotonic()

    def ordered() -> Iterator[Line]:
        first = tickets(lines)
        if first:
            ask(first)
            yield from first
            bad = copies(first)
            late = [ln.symbol for ln in first if ln in parked or not _last_held(path, day, ln)]
            late += [
                f"{ln.symbol} (its copy with dividends)"
                for ln in first
                if (ln.symbol, ln.venue) in bad and ln.symbol not in late
            ]
            said = f"tickets' lines final: {len(first) - len(late)} of {len(lines)}"
            said += " lines of the night"
            said += f"; not final: {', '.join(late)}" if late else ""
            say(said)
            took = int((time.monotonic() - began) // 60)
            ended = f"pass ended, {len(late)} of them not final," if late else "lines were final"
            say(f"night: the tickets' {ended} {took} min after the start")
        rest = [ln for ln in lines if ln not in first]
        ask(rest)
        yield from rest

    return ordered()


def _last_session(line: Line, day: date) -> date:
    return venues.sessions(line.venue, day - timedelta(14), day - timedelta(1))[-1]


def _last_held(path: Path, day: date, line: Line) -> bool:
    try:
        held = bars.daily(path, line)
    except (LookupError, FileNotFoundError):  # a line never written holds nothing
        return False
    return any(bar.day == _last_session(line, day) for bar in held)


def _why(answer: store.Answer) -> str:
    said = answer.reason if isinstance(answer, Refused) else ""
    return said.removeprefix(f"{history.GATEWAY_AWAY}: ")


def away(top: Top) -> list[Line]:
    """The lines whose ask never reached the broker or was never heard: the gateway down, silent
    or restarting."""
    return [line for line, answer in top.items() if history.unreached(answer)]


def retried(
    day: date,
    top: Top,
    broker: Broker,
    keep: Callable[[Line, store.Answer], object],
    left: float,
    clock: Callable[[], float] = time.monotonic,
) -> str:
    """The lines the pass did not reach, asked once more at the end of the night's work (the
    gateway's 03:00 restart falls inside it) in the seconds of asking the first pass left, those
    answered given to keep; then how many lines the broker did not answer, said."""
    stage("the lines the broker missed")
    again = asked(day, away(top), broker, clock, left)
    for line, answer in again.items():
        if not isinstance(answer, Refused):
            keep(line, answer)
    top = top | again
    lost = sum(isinstance(a, Refused) for a in top.values())
    gone = f", the gateway away for {len(away(top))}" if away(top) else ""
    stage("the source audit")  # the night's next step
    return f"; {lost} lines the broker did not answer{gone}"


def judged(
    line: Line, answer: store.Answer, day: date, shelf: list[Bar], broker: store.Answer | None
) -> tuple[list[Bar], set[date], Parked | None]:
    """THE ONE JUDGEMENT with the broker's bars on top: the bars kept, the days that are truly the
    broker's, and the park. A day the broker's bar was thrown out and the archive holds is judged
    again on the archive's, so no good day is lost; and a day another source's bar stands is not
    the broker's (its frozen run is dropped, and the archive's bars fill it)."""
    kept, _, park = store.judge(line, answer, day, shelf=shelf, broker=broker)
    if broker is None or isinstance(broker, Refused):
        return kept, set(), park
    heard = {bar.day: bar for bar in broker}
    others = set() if isinstance(answer, Refused) else {bar.day for bar in answer}
    if lost := (heard.keys() & others) - {bar.day for bar in kept}:
        rest = [bar for bar in broker if bar.day not in lost]
        kept, _, park = store.judge(line, answer, day, shelf=shelf, broker=rest)
    return kept, {bar.day for bar in kept if heard.get(bar.day) == bar}, park


def in_full(line: Line, day: date, held: Sequence[Bar], broker: store.Answer | None) -> bool:
    """True when the archive has nothing to add: on the sessions both give, the broker's closes
    are on the kept prices' scale, and judged together they miss no session of the last hundred
    days kept, each of the broker's bars standing, with nothing to park."""
    if broker is None or isinstance(broker, Refused) or not held:
        return False
    kept_close = {bar.day: bar.close for bar in held}
    both = [(bar.close, kept_close[bar.day]) for bar in broker if bar.day in kept_close]
    if not both or any(abs(new / old - 1) > store.AGREE for new, old in both):
        return False
    kept, _, park = judged(line, tuple(held), day, [], broker)
    days = {bar.day for bar in kept}
    since = max(min(kept_close), day - timedelta(100))
    wanted = set(venues.sessions(line.venue, since, _last_session(line, day)))
    return park is None and wanted | {bar.day for bar in broker} <= days


def timed(broker: Broker, spent: list[float]) -> Broker:
    """The broker's ask, the seconds of each added to spent."""

    def ask(lines: Sequence[Line], day: date) -> dict[Line, store.Answer]:
        began = time.monotonic()
        try:
            return broker(lines, day)
        finally:  # an ask that failed took its time too
            spent[0] += time.monotonic() - began

    return ask


def write(path: Path, line: Line, theirs: Sequence[Bar], held: Sequence[Bar]) -> None:
    """The broker's bars written as its own, over a free one; a day already held as the broker's
    at the same prices is not written again, so a night that changes nothing takes no lock."""
    if not theirs:
        return
    try:
        sources = bars.by_day(path, line)
    except (LookupError, FileNotFoundError):  # a line never written holds nothing
        sources = {}
    stood = {bar.day: bar for bar in held}
    new = [b for b in theirs if sources.get(b.day) != Source.IBKR or stood.get(b.day) != b]
    if new:
        with bars.writing(path, Source.IBKR) as opened:
            opened.daily(line, new)


def unfilled(
    path: Path, line: Line, day: date, theirs: set[date], broker: store.Answer | None
) -> None:
    """The last session before day, asked of the broker and not held as its own: its words kept,
    whether the archive filled the day or no source did."""
    if broker is None:
        return
    session = _last_session(line, day)
    if session not in theirs:
        said = broker.reason if isinstance(broker, Refused) else "no bar of its stood"
        fallbacks.keep(path, line, session, Source.ARCHIVE, [f"ibkr: {said}"])
