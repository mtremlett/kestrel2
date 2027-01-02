"""day_parts - the day's published record: its fields, its verdict and the file that keeps
it, read and written as the desk's records; and the day's smaller steps (signals left
unreached, the loss-limit alert, the stop to put back, lines no rule read, where the book
stands, the lines due, what the gate reads before a buy). desk.day gives them to its callers."""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from enum import Enum
from functools import partial
from pathlib import Path

from desk import book, day_money, halt, venues
from desk.book_fills import _summed
from desk.book_parts import Rows, read_once
from desk.halt import Blocker
from desk.lines import TRADED, YARDSTICK, Line
from desk.orders import (
    BALANCED_WORD,
    Aged,
    Charges,
    Settings,
    is_zoo,
    moves,
    order_id_of,
    pennies,
    strategy_of,
)
from desk.risk import (
    RESTART_WAIT_DAYS,
    Restart,
    Resumed,
    Standing,
    Unrated,
    fall_limit,
    restart_size,
)
from desk.store import Bar
from desk.store_parts import upto
from desk.strategy import STRATEGIES, Action, Decision
from desk.trend import INDEX, TREND_SESSIONS

RECORDS = "records.csv"
FALL_RELEASE = "fall_release.txt"  #: his word, one ISO date: the fall counts from that day on
FALL_READ = "fall_release_read.txt"  #: the desk's own: the release it last read
FALL_CAUSE = "fall_cause.txt"  #: one line, his hand: the day of a big fall, then why it fell
FALL_SIGNED = "fall_signed.txt"  #: his hand, one ISO date: the day he signs after a second fall
#: the S&P 500 by venue and fund, the first that can be read: New York's, else the one in pounds
SP500_FUNDS = (("US", INDEX["US"]), (YARDSTICK.venue, YARDSTICK.symbol))
FX = ("currency", "interest")
MONEY = ("day", "profit", *Charges.__dataclass_fields__, "market", "worth", "counted", "heat", *FX)
PARTS = ("own", "zoo", "inc", "own_worth", "zoo_worth", "inc_worth")  #: by Side: profit, then worth
HEADER = (*MONEY, *PARTS, "halted", "stopped", "differ")
HALTS_AT = HEADER.index("halted")  #: then stopped, then the lines that differ, as many as there are
BEFORE_INC = [n for n in HEADER if n not in ("inc", "inc_worth")]  #: before the inc side was kept
BEFORE_PARTS = [*MONEY, *HEADER[len(MONEY) + len(PARTS) :]]  #: before the sides were kept
ONE_ZOO = [*MONEY, "zoo", *BEFORE_PARTS[len(MONEY) :]]  #: when the record kept the zoo's part alone
BEFORE_FX = [*MONEY[: -len(FX)], *BEFORE_PARTS[len(MONEY) :]]  #: by place: Charges has a currency
BEFORE_HEAT = [name for name in BEFORE_FX if name != "heat"]  #: and until the heat


class Clause(Enum):
    """THE CLAUSES OF A CLEAN FIRST-LIGHT DAY (NS-06), each held or not by itself."""

    BOOK = "the book was the broker's"
    HALT = "no halt was in force"
    SENT = "its orders were sent"
    UNSTOPPED = "none of its orders was stopped by a halt or the kill switch"


@dataclass(frozen=True)
class Record:
    """One day, as published: pounds, each amount rounded once, to the penny, where the record
    is made. A day whose book is not the broker's names the lines and has no profit; no other
    day lacks one. With it, kept exact, what the next day's record carries on from. A day with
    a halt in force names it, and keeps its number. THE DAY'S VERDICT (NS-06): it counts only
    if its book was the broker's, no halt was in force, and its orders were sent, none of
    them stopped for a halt or the kill switch."""

    day: date
    #: The book's gain after every cost, since the last record that carried one: the day's
    #: own, unless days before it were withheld. None when the book is not the broker's.
    profit: Decimal | None
    costs: Charges  #: every cost behind that gain, line by line: none can be left out
    market: Decimal  #: what the capital would have earned simply holding the market those days
    mismatches: tuple[str, ...]  #: lines where the desk's book and the broker's differ
    worth: Decimal  #: what the book held at the day's end was worth: the next record opens here
    counted: int  #: the ledger's fills dated by the day, each counted by a record up to this one
    #: the halts in force that day, each by the moment it was called, as halt.kept stood. A
    #: record made without these two says nothing was sent, and does not count
    halted: tuple[datetime, ...] = ()
    stopped: int | None = None  #: signals the kill switch or a halt refused; None, none sent
    #: THE BOOK'S HEAT, reported only: the pounds lost if every stop held at the day's end were
    #: hit, each line at its stop or, if worse, its worst recorded overnight gap (_heat). None:
    #: not recorded (a record made before the heat, or a held line whose stop level was not kept)
    heat: Decimal | None = None
    #: KEPT BESIDE THE PROFIT, NOT IN IT (BIC-03, BIC-04): the pounds the currency's move gave the
    #: closed trades and the open holdings, and the interest idle cash earned since the first fill,
    #: as the day ended. None: not recorded (a record before them, or a fill's day's rate unkept)
    currency: Decimal | None = None
    interest: Decimal | None = None
    #: THE PROFIT BY SIDE (book.Side), each since its last record that kept it, by one pricing
    #: path: the desk's own (what its limits count) and the zoo's. None: not recorded, or a line
    #: of that side owed its close; a refusal on one side never withholds the other. The INCUBATE
    #: rules' (inc) apart from both (R-MONEY-87): None too in a record kept before it
    own: Decimal | None = None
    zoo: Decimal | None = None
    inc: Decimal | None = None
    own_worth: Decimal | None = None  #: what each side's holdings were worth at the day's end:
    zoo_worth: Decimal | None = None  #: the next record's side opens here, as the whole does
    inc_worth: Decimal | None = None
    counts: bool = field(init=False)  #: the verdict

    def __post_init__(self) -> None:
        object.__setattr__(self, "counts", self.clauses == frozenset(Clause))
        if (self.profit is None) != bool(self.mismatches):
            raise ValueError(
                f"{self.day}: a profit of {self.profit} with the book and the broker's "
                f"differing on {list(self.mismatches)}"
            )

    @property
    def clauses(self) -> frozenset[Clause]:
        """The clauses of a clean day this day held: it counts when it held them all."""
        held = {
            Clause.BOOK: self.profit is not None,
            Clause.HALT: not self.halted,
            Clause.SENT: self.stopped is not None,
            Clause.UNSTOPPED: not self.stopped,
        }
        return frozenset(clause for clause, ok in held.items() if ok)

    def worth_of(self, on: book.Side) -> Decimal | None:
        """The worth this record kept for one side's holdings: the one pick of a side's column."""
        side = book.Side
        return {side.DESK: self.own_worth, side.ZOO: self.zoo_worth, side.INC: self.inc_worth}[on]


def _row(r: Record) -> tuple[object, ...]:
    """A record as it is kept: the lines that differ last, as many as there are."""
    money = (
        r.day,
        r.profit,
        *r.costs.amounts,
        r.market,
        r.worth,
        r.counted,
        *(getattr(r, name) for name in HEADER[HEADER.index("heat") : HALTS_AT]),
    )
    return (*money, " ".join(h.isoformat() for h in r.halted), r.stopped, *r.mismatches)


def records(root: Path) -> tuple[Record, ...]:
    """Every day's record the desk has published, oldest first, as it was published. A file
    there whose first line is not the records' own names is an error, never a day short. A
    row that ends at its money is a record made without its halts: it does not count. Read
    once, and grown by each day's record (book_parts.Rows): a day asks for them five times."""
    path = root / RECORDS
    return read_once(path, _RECORDS) if path.exists() else ()


def _made(rows: list[list[str]]) -> tuple[Record, ...]:
    if rows[:1] == [ONE_ZOO]:  #: records made with the zoo's part alone: its sides are unknown
        rows = [BEFORE_PARTS, *(row[:13] + row[14:] for row in rows[1:])]
    if rows[:1] == [BEFORE_HEAT]:  #: records made before the heat have none
        rows = [BEFORE_FX, *(row[:10] + [""] + row[10:] for row in rows[1:])]
    if rows[:1] == [BEFORE_FX]:  #: records made before currency and interest have none
        rows = [BEFORE_PARTS, *(row[:11] + ["", ""] + row[11:] for row in rows[1:])]
    if rows[:1] == [BEFORE_PARTS]:  #: records made before the sides have none
        rows = [list(HEADER), *(row[:13] + [""] * len(PARTS) + row[13:] for row in rows[1:])]
    if rows[:1] == [BEFORE_INC]:  #: records made before the incubating side have it blank
        rows = [list(HEADER), *(row[:15] + [""] + row[15:17] + [""] + row[17:] for row in rows[1:])]
    if rows[:1] != [list(HEADER)]:
        raise ValueError("not the desk's records")
    return tuple(map(_one, rows[1:]))


def _one(row: list[str]) -> Record:
    """A record from its row, the halts' two places blank in a row that ends at its money."""
    row = row + [""] * (HALTS_AT + 2 - len(row))
    return Record(
        date.fromisoformat(row[0]),
        Decimal(row[1]) if row[1] else None,
        Charges(*map(Decimal, row[2:7])),
        Decimal(row[7]),
        tuple(row[HALTS_AT + 2 :]),
        Decimal(row[8]),
        int(row[9]),
        tuple(map(datetime.fromisoformat, row[HALTS_AT].split())),
        int(row[HALTS_AT + 1]) if row[HALTS_AT + 1] else None,
        *(Decimal(row[i]) if row[i] else None for i in range(10, HALTS_AT)),
    )


_RECORDS = Rows(_made, lambda kept, rows: (*kept, *map(_one, rows)))


def recorded_to(root: Path, kept: Sequence[Record], day: date) -> date:
    """The day the records run to, each session after it owed one of its own: the last record's
    or, with none, the day before the ledger's first fill (day's eve, never traded)."""
    if kept:
        return kept[-1].day
    first = min((fill.day for fill in book.fills(root)), default=day)
    return min(first, day) - timedelta(days=1)


def _unreached(
    root: Path, day: date, decided: Sequence[Decision], sent: Sequence[book.Sent], dead: Exception
) -> None:
    """NO SIGNAL HALF-PROCESSED (TST-08): each signal still without an answer when the desk died
    goes on the morning's list, saying so; it is decided again when the desk starts."""
    answered = {s.order_id for s in sent}
    why = f"not reached, the desk stopped on {type(dead).__name__}: {dead}"
    names = (order_id_of(d) for d in decided if d.action is not Action.HOLD)
    left = [halt.Blocked(n, Blocker.BROKER, 0, f"{n}: {why}") for n in names if n not in answered]
    halt.note(root, day, left)


def _alert(root: Path, day: date, settings: Settings, tell: book.Tell | None) -> None:
    """ON PAPER A LOSS LIMIT REACHED IS TOLD TO HIM (halt.drawdown): the buys still go, the gate
    having refused them if the limit is past; recorded once for the day. A LOSS NOBODY WORKED OUT
    (the guarded session's record with no profit for the desk) is told unjudged, never as none."""
    at = datetime.combine(day, time(), UTC)
    words = [halt.drawdown(root, at, standing(root, day), settings)]
    kept = records(root)[-7:]  #: the guarded session is at the tail: a day never reads them all
    session = _guarded_session(day, kept)
    if any(r.day == session and r.profit is None and r.own is None for r in kept):
        why = f"the record of {session} has no profit figure for the desk"
        words.append(f"DRAWDOWN ALERT: the day's loss limit cannot be judged: {why}.")
    if any(words) and tell is not None:
        tell(f"drawdown {day}", " ".join(filter(None, words)))
    if isinstance(unread := _since(root, day), str) and tell is not None:
        tell(f"release unread {day}", f"HIS RELEASE IS UNREAD, so buys wait: {unread}")


def _barred(d: Decision) -> book.Sent:
    """The answer for a buy by a strategy that met its kill condition: not sent, and why."""
    name = order_id_of(d)
    why = f"{name}: not sent, {d.strategy} met its kill condition and buys nothing"
    return book.Sent(name, 0, why, Blocker.GATE)


def _had_stop(stop: str, kept: Mapping[str, Decimal]) -> bool:
    """Whether the stop was ever kept: one of the five bought with no level never had one."""
    return stop in kept or stop.split("-")[1] not in STRATEGIES


def _bare(
    root: Path,
    day: date,
    held: Mapping[str, int],
    unsure: set[str],
    stops: Sequence[book.Difference],
) -> None:
    """A HOLDING WITH NO STOP: each line whose shares the broker holds as the book does, with
    fewer of them under a stop resting there, goes on the day's list under the stop it is due
    (its newest buy's, at the level kept for it, book.levels), saying what to put back."""
    kept = book.levels(root)
    due = {f.symbol: f"{f.order_id}-stop" for f in book.fills(root) if f.quantity > 0}
    resting = {d.name: d.broker for d in stops}
    level = {s: kept.get(due[s], "a level never kept, so set one by hand") for s in held}
    bare = [
        halt.Blocked(
            due[s],
            Blocker.BOOK,
            0,
            f"{s}: {n} shares held, {resting[s]} under a stop at"
            f" the broker; put back {due[s]}, selling {n} at {level[s]}",
        )
        for s, n in held.items()
        if s in resting and s not in unsure and resting[s] < n and _had_stop(due[s], kept)
    ]
    halt.note(root, day, bare)


def _unread(root: Path, lines: Sequence[Line], due: Mapping[str, Line], day: date) -> None:
    """Open the morning's list with the lines no rule could decide: its venue trades today
    and its bars do not end at the session before. A line read now leaves the list."""
    late = [s.symbol for s in lines if s.symbol not in due and venues.sessions(s.venue, day, day)]
    why = f"no bar for the session before {day}, so no rule decided"
    unread = [halt.Blocked(symbol, Blocker.UNREAD, 0, f"{symbol}: {why}") for symbol in late]
    halt.note(root, day, unread, (line.symbol for line in lines))


#: said in a buy's refusal when the restart rule could not be answered: the holding owes a top-up
RULE_UNANSWERED = "the restart rule could not be answered"


def _unrecorded(root: Path, kept: Sequence[Record], day: date) -> str | None:
    """The past sessions of either market with no record, in words; None if each has its own. They
    run unbroken from the last record, so the first and the last name them all. Today owes none."""
    one = timedelta(days=1)
    since, markets = recorded_to(root, kept, day) + one, {line.venue for line in TRADED}
    owed = sorted({on for v in markets for on in venues.sessions(v, since, day - one)})
    if not owed:
        return None
    which = f"{owed[0]}" if len(owed) == 1 else f"{len(owed)} sessions, {owed[0]} to {owed[-1]}"
    return f"and whether one came is not known: no record yet for {which}"


@dataclass(frozen=True)
class Loss:
    """One record's pounds lost (negative: gained), with the session it was made in."""

    day: date
    pounds: Decimal


def _guarded_session(day: date, losses: Sequence[Loss | Record]) -> date:
    """The session the day limit guards: today's when its record is kept, else the last day
    before it that a traded line's venue was open (risk.Standing.day_loss, 'the last published
    session'; the one calendar, venues.sessions). Only a loss dated it counts, and only the
    day's ISO week is read, so Friday's never limits Monday (#2039)."""
    if any(n.day == day for n in losses):
        return day
    first = day - timedelta(days=14)
    open_days = {on for v in {x.venue for x in TRADED} for on in venues.sessions(v, first, day)}
    return max(on for on in open_days if on < day)


def standing(root: Path, day: date, zoo: bool = False, room: Settings | None = None) -> Standing:
    """WHERE THE BOOK STANDS AGAINST ITS LOSS AND ORDER-RATE LIMITS when the day opens
    (canon B1, risk.loss_limit): the day's loss is the pounds lost on the guarded session
    (_guarded_session; 0 when it gained, was withheld or has no record), the week's the net
    pounds lost over the records of day's own ISO week, and the new lines the lines first bought
    today. THE ZOO STANDS APART
    (orders.is_zoo, his 22 Nov ruling): the desk's standing leaves out the zoo's part of each
    record (Record.zoo: its costs and open trades too) and its lines, and the zoo's own (zoo)
    counts them alone, so neither spends the other's. room: the settings a big fall is known
    under, given for a buy of the desk's own, which is then at half size after one (_resumed)."""
    fills = book.fills(root)
    kept = records(root)
    made = _zoo_made(root, kept)
    iso, this = day.isocalendar()[:2], list[Loss]()
    for r in reversed(kept):  #: in day order: the week's are read back from the last
        if (on := r.day.isocalendar()[:2]) < iso:
            break
        this += [Loss(r.day, -_part(r, zoo, made))] if on == iso else []
    session = _guarded_session(day, this)
    lost = sum((n.pounds for n in this if n.day == session), Decimal(0))
    week = sum((n.pounds for n in this), Decimal(0))
    bought = {
        f.symbol
        for f in fills
        if f.day == day and f.quantity > 0 and book.kind(f.order_id) == ("zoo" if zoo else "desk")
    }
    lost, week = max(lost, Decimal(0)), max(week, Decimal(0))
    stands = Standing(lost, week, len(bought), _fall(root, day, kept, zoo, made))
    if zoo:
        return stands
    if isinstance(_since(root, day), str):  #: RB-1296: no bad file sells on the fall of all time
        total, peak, *_ = _ran(root, day, kept, made, read_last=True)
        stands = replace(stands, sale_fall=peak - total)
    return replace(stands, resumed=_resumed(root, day, kept, made, room))


def _since(root: Path, day: date) -> date | str:
    """The day the fall is counted from: his release's (FALL_RELEASE), once given; else any. One
    that cannot be read is named, in words, never guessed."""
    file = root / FALL_RELEASE
    if not file.exists():
        return _keep_read(root, date.min)
    try:
        text = file.read_text("utf-8-sig").strip()  # bounded: one date, his hand
        since = date.fromisoformat(text) if text else date.min
    except (OSError, ValueError) as e:  #: said in the answer of every buy it refuses
        return f"{FALL_RELEASE} must hold one ISO date: {e}"
    #: a release not yet given lifts nothing
    return _keep_read(root, since if since <= day else date.min)


def _last_read(root: Path) -> date:
    """The release the desk last read (FALL_READ); any day if none, or the last was withdrawn."""
    file = root / FALL_READ
    text = file.read_text("utf-8").strip() if file.exists() else ""  # bounded: one date
    return date.fromisoformat(text) if text else date.min


def _keep_read(root: Path, since: date) -> date:
    """The release as just read, kept beside the records: none empties what was kept."""
    if since != _last_read(root):
        (root / FALL_READ).write_text("" if since == date.min else f"{since}\n", "utf-8")
    return since


def _resumed(
    root: Path,
    day: date,
    kept: Sequence[Record],
    made: Mapping[date, Decimal],
    room: Settings | None,
) -> Resumed | None:
    """SINCE WHEN THE DESK BUYS AGAIN (risk.restart_size): from his release's day and, under a room,
    after a big fall with no release on or after its last day, from the day the restart rule's wait
    ended in a buy (_bought_again). Of the two the one that leaves a buy the less, so an older
    release is never let off by a later fall; None with neither. The pot is the desk's own records
    summed (never the zoo's): the pounds it stands over the capital, as it was when that day opened
    and as it is now."""
    since = _since(root, day)
    if isinstance(since, str):  #: unread: every buy that asks the rule is refused (restart)
        return None
    falls = _ran(root, day, kept, made, room)[2] if room else ()
    began = [_bought_again(root, falls[-1][1], day)] if falls and falls[-1][1] > since else []
    began += [since] if since > date.min else []
    if not began:  #: nothing to size by, so no record is summed: a day's work stays flat
        return None
    now = sum((_part(r, False, made) for r in kept), Decimal(0))
    pots = (
        Resumed(
            _waited(on, day),
            now,
            sum((_part(r, False, made) for r in kept if r.day < on), Decimal(0)),
        )
        for on in began
    )
    return min(pots, key=part_of_room)


def _bought_again(root: Path, fell: date, day: date) -> date:
    """The day buying began again once the wait after a fall's last day was served: the first buy of
    the five or of the four-line holding since; today while there is none, however late."""
    ours = {*STRATEGIES, BALANCED_WORD}
    bought = (f.day for f in book.fills(root) if f.quantity > 0 and strategy_of(f.order_id) in ours)
    return min((on for on in bought if _waited(fell, on) >= RESTART_WAIT_DAYS), default=day)


def part_of_room(back: Resumed | None) -> Decimal:
    """The share of its room a buy is sized to: the whole, or risk.restart_size's once buying
    began again after a big fall, so a buy is made smaller and not only refused at the gate."""
    if back is None:
        return Decimal(1)
    return restart_size(
        days_since_restart=back.days_since_restart,
        worth=back.worth,
        restarted_at=back.restarted_at,
    )


def _waited(last: date, day: date) -> int:
    """London's whole sessions between two days, neither of them counted."""
    one = timedelta(days=1)
    return len(venues.sessions("LSE", last + one, day - one))


#: the running total, its highest, each big fall's first and last day, whether the newest has healed
#: since, and the last record's day
Fell = tuple[Decimal, Decimal, tuple[tuple[date, date], ...], bool, date]


def _ran(
    root: Path,
    day: date,
    kept: Sequence[Record],
    made: Mapping[date, Decimal],
    room: Settings | None = None,
    read_last: bool = False,
) -> Fell:
    """The desk's own records summed since his release, and under a room EVERY BIG FALL of all its
    records, oldest first: the first and the last day they stood at or past the fall limit
    (risk.fall_limit). It is one fall until the book is back at its highest, or stood clear of the
    limit the whole wait, or he released it: his release begins the sum afresh and wipes no fall.
    Carried on from yesterday's records (_summed); old ones are split by the trips (made), so
    summed afresh."""
    none, released = Decimal(0), _since(root, day)
    #: unread lifts nothing, save for the sale's question (standing)
    unread = _last_read(root) if read_last else date.min
    since = unread if isinstance(released, str) else released
    limit = (room.capital, room.peak_fall) if room else None

    def more(run: Fell, new: Sequence[Record]) -> Fell:
        total, peak, falls, healed, last = run
        for r in new:
            if last < since <= r.day:
                total, peak, healed = none, none, True
            last = r.day
            total += _part(r, False, made)
            peak = max(peak, total)
            healed = healed or total == peak
            if limit and fall_limit(Standing(none, none, 0, peak - total), *limit) is not None:
                if healed or _waited(falls[-1][1], r.day) >= RESTART_WAIT_DAYS:
                    falls = (*falls, (r.day, r.day))
                else:
                    falls = (*falls[:-1], (falls[-1][0], r.day))
                healed = False
        return total, peak, falls, healed, last

    fresh = partial(more, (none, none, (), True, date.min))
    key = ("fall", root, since, limit)
    run = fresh(kept) if made else _summed(key, tuple(kept), fresh, more)
    #: no record yet since his release: the sum is nothing, whatever it stood at before
    return run if run[4] >= since else (none, none, *run[2:])


def _cause(root: Path, first: date, last: date) -> bool | str:
    """Whether the cause of the fall of those days is written down (FALL_CAUSE): one dated any
    other day is another fall's. One that cannot be read is named, in words."""
    file = root / FALL_CAUSE
    if not file.exists():
        return False
    try:
        (line,) = file.read_text("utf-8-sig").strip().splitlines()  # bounded: one line, his hand
        on, _ = line.split(maxsplit=1)
        return first <= date.fromisoformat(on) <= last
    except (OSError, ValueError) as e:  #: said in the answer of every buy it refuses
        return f"{FALL_CAUSE} must hold one line, the day of the fall and then its cause: {e}"


def _signed(root: Path, day: date) -> date | str | None:
    """The day he signed after a second big fall (FALL_SIGNED); None if he has not, or dated it
    after today: not given yet. One that cannot be read is named, in words."""
    file = root / FALL_SIGNED
    if not file.exists():
        return None
    try:
        on = date.fromisoformat(file.read_text("utf-8-sig").strip())  # bounded: one date, his hand
    except (OSError, ValueError) as e:  #: said in the answer of every buy it refuses
        return f"{FALL_SIGNED} must hold one ISO date, the day he signed: {e}"
    return on if on <= day else None


def _index(bars: Mapping[str, Sequence[Bar]], day: date) -> tuple[Decimal, Decimal] | None:
    """The S&P 500's last close and 200-day average by the first of SP500_FUNDS whose bars reach the
    session before day and are 200 or more; None if neither's do."""
    for venue, symbol in SP500_FUNDS:
        held = bars.get(symbol, ())[-TREND_SESSIONS:]
        at = held[-1].day if held else day
        if len(held) == TREND_SESSIONS and venues.sessions(venue, at, day) == (at, day):
            return held[-1].close, sum((b.close for b in held), Decimal(0)) / len(held)
    return None


def restart(
    root: Path, settings: Settings, day: date, bars: Mapping[str, Sequence[Bar]]
) -> Restart | str | None:
    """WHAT THE RESTART RULE READS BEFORE THE DESK'S OWN DAILY BUYS (risk.restart_refused), once a
    round: None if the book never fell to the limit, or not since his release, or one of the five
    has bought since the wait was served (this rule let it, so buying has begun again: it is no
    standing filter), and the reason in words when the S&P 500, the cause or his signature cannot
    be read, or his release (whether or not the book fell), or first, WHILE A PAST SESSION'S
    RECORD IS OWED (RB-1014): a fall could be hidden in it, and his release does not lift that, the
    record does. The days counted are London's whole sessions since the last day of the fall,
    today's own not among them. THE FALLS ARE DATED THE NEARER WAY, each earlier one by its last
    day and the newest by its first, so a long fall is never let off his signature. bars: by
    symbol."""
    kept = records(root)
    if owed := _unrecorded(root, kept, day):
        return owed
    if isinstance(since := _since(root, day), str):
        return since
    falls = _ran(root, day, kept, _zoo_made(root, kept), settings)[2]
    if not falls or falls[-1][1] < since:
        return None
    *earlier, fall = falls
    bought = (
        f.day for f in book.fills(root) if f.quantity > 0 and strategy_of(f.order_id) in STRATEGIES
    )
    if any(_waited(fall[1], on) >= RESTART_WAIT_DAYS for on in bought):
        return None
    index, cause, signed = _index(bars, day), _cause(root, *fall), _signed(root, day)
    if index is None:
        return f"the S&P 500 cannot be read: no fund of it has {TREND_SESSIONS} fresh closes"
    if isinstance(cause, str):
        return cause
    if isinstance(signed, str):
        return signed
    days = (*(last for _, last in earlier), fall[0])
    return Restart(_waited(fall[1], day), *index, cause, days, signed)


def _fall(
    root: Path, day: date, kept: Sequence[Record], zoo: bool, made: Mapping[date, Decimal]
) -> Decimal:
    """The pounds the desk's records so far stand below their highest running total (AG-05); the
    zoo's own standing is never charged it (0). HIS RELEASE LIFTS IT: with a date in
    FALL_RELEASE the running total starts on that day, so the fall halt holds until he gives it."""
    total, peak, *_ = _ran(root, day, kept, made)
    return Decimal(0) if zoo else peak - total


def _part(r: Record, zoo: bool, made: Mapping[date, Decimal]) -> Decimal:
    """One side's pounds of a record: its own column. A record made before the sides (neither kept)
    gives the zoo its closed trips' pounds (_zoo_made) and the desk the rest; a side the record
    has no pounds for counts 0 for the zoo, its loss falling to the next; for the desk, the whole
    profit less the zoo's: a desk side that could not open never reads as 0 beside a loss."""
    if r.own is None and r.zoo is None:
        theirs = made.get(r.day, Decimal(0))
        return Decimal(0) if r.profit is None else (theirs if zoo else r.profit - theirs)
    if zoo or r.own is not None:
        part = r.zoo if zoo else r.own
        return Decimal(0) if part is None else part
    #: with no profit its opening failed
    return Decimal(0) if r.profit is None else r.profit - (r.zoo or Decimal(0))


def rate_owed(
    root: Path, archive: Mapping[Line, Sequence[Bar]], day: date, since: date, counted: int
) -> dict[str, book.Side]:
    """THE FILLS THIS RECORD COUNTS OWED THEIR RATE (book._rate_owed): by the day, past the counted
    first of those by since (as book.dealt), each named once (NO_RATE_OWED) with the side holding
    it. book.dealt leaves its money out, so a record counting it would lose it for good: that
    record is withheld, and the first made once the rate is kept counts it."""
    if not book._unrated(root, archive):  #: none owed: no fill priced again each day (pattern 26)
        return {}
    settled = [f.execution_id for f in book.fills(root) if f.day <= since][:counted]  #: counted
    owed = set(book._rate_owed(root, archive)).difference(settled)
    named = dict[str, book.Side]()
    for f, side in book.holders(root):
        if f.execution_id in owed and f.day <= day:
            fill = f"{f.symbol} {f.execution_id}"
            if f"{fill}{day_money.NO_RATE_OWED}" in named:  #: a sale of two sides' shares
                fill = f"{fill} {side.value}"
            named[f"{fill}{day_money.NO_RATE_OWED}"] = side
    return named


def sides(
    root: Path,
    archive: Mapping[Line, Sequence[Bar]],
    day: date,
    kept: Sequence[Record],
    unlike: Collection[str],
    owed: Collection[book.Side] = (),
) -> tuple[Decimal | None, ...]:
    """The day's profit and worth of the desk's own side, the zoo's and the INCUBATE rules'
    (side_profit), in PARTS' order; none for a side with a line unlike the broker's (side_profit)
    or a fill owed its rate (rate_owed): the others' are."""
    made = [
        (None, None) if s in owed else side_profit(root, archive, day, kept, s, unlike)
        for s in (book.Side.DESK, book.Side.ZOO, book.Side.INC)
    ]
    return *(m[0] for m in made), *(m[1] for m in made)


def side_profit(
    root: Path,
    archive: Mapping[Line, Sequence[Bar]],
    day: date,
    kept: Sequence[Record],
    on: book.Side,
    unlike: Collection[str] = (),
) -> tuple[Decimal | None, Decimal | None]:
    """THE DAY'S PROFIT OF ONE SIDE, by the book's one pricing path (book.dealt, worth): its
    holdings' change in worth since its last record that kept it, from the worth that record kept
    (the last record with a profit, made before the side was kept, anchors its first, its worth
    priced afresh: before the sides, or before inc), its cash and its costs, after every cost.
    With its worth at the day's end; neither if a line of the side owes its close, or its opening
    cannot be priced: its profit is withheld, the next carries it. A side withheld for its close,
    its rate, or a book unlike the broker's withholds the whole profit too (publish), so a record
    with a profit and the side blank was made before it; else its opening there could not be
    priced, never by a later record either, and the next opens from that record's own closes.
    A line unlike the broker's that is the side's own (_touched) blanks it; a line that is no
    side's blanks only the whole profit, so that record keeps the sides beside none."""
    kept_it = (r for r in reversed(kept) if r.worth_of(on) is not None)
    old = (r for r in reversed(kept) if r.profit is not None)  #: none kept the side: before it
    anchor = next(kept_it, None) or next(old, None)
    since, counted = (anchor.day, anchor.counted) if anchor else (day, 0)
    if anchor is None:
        since = (kept[0].day if kept else day) - timedelta(days=1)
    worth = None if anchor is None else anchor.worth_of(on)  #: None: a record before its side
    if unlike and _touched(root, archive, on, unlike, since):
        return None, None
    opened, was = (
        day_money.worth(root, archive, since, book.pounds_per(root), on, counted)
        if worth is None
        else (worth, ())
    )
    cash, costs = book.dealt(root, archive, day, since, counted, on)
    now, owed = day_money.worth(root, archive, day, book.pounds_per(root), on)
    return (None, None) if owed or was else (pennies(now - opened + cash - costs.total), now)


def _touched(
    root: Path,
    archive: Mapping[Line, Sequence[Bar]],
    on: book.Side,
    unlike: Collection[str],
    since: date,
) -> bool:
    """Whether a line unlike the broker's is the side's: it holds it, has filled it since its
    opening, or an order of its since then may have reached the broker, its fill never heard
    (book.reached). A line only the broker holds, which no side's order reached, is no side's."""
    shares = book.own(root, book.positions(root), on)
    if any(
        f.symbol in unlike and side is on and (f.day > since or f.symbol in shares)
        for f, side in book.holders(root)
    ):
        return True
    opened = {  #: each line's last session by the opening: an order sent after it reads none older
        line.symbol: bars[upto(bars, since) - 1].day
        for line, bars in archive.items()
        if upto(bars, since)
    }
    went = book.reached(root)
    return any(
        x.symbol in unlike
        and x.order_id in went
        and x.strategy != "stranger"  #: the sale of a stray, never what made it
        and book.side_of(x.order_id) is on
        and x.session >= opened.get(x.symbol, since)
        for x in book.chains(root)
    )


def _zoo_made(root: Path, kept: Sequence[Record]) -> dict[date, Decimal]:
    """The zoo's pounds after every cost by the day each of its round trips closed: none unless a
    record was kept before the sides, for only those need the trips (_part)."""
    made = dict[date, Decimal]()
    old = any(True for r in kept if r.own is None and r.zoo is None)  #: one call, not one a record
    if not (old and any(is_zoo(f.order_id) for f in book.fills(root))):
        return made
    for trip in book.round_trips(root, TRADED):
        if is_zoo(trip.buy.order_id):
            made[trip.sell.day] = made.get(trip.sell.day, Decimal(0)) + trip.profit
    return made


def _due(line: Line, bars: Sequence[Bar], day: date) -> bool:
    """The line's venue trades on day and its last bar is the session before: decisions
    dated any other day are not acted on."""
    return bool(bars) and venues.sessions(line.venue, bars[-1].day, day) == (bars[-1].day, day)


def closed_age(line: Line, closed: date, today: date) -> Aged:
    """How old a close is, for the gate (Order.aged): the whole sessions of the line's own venue
    missed since its day, today's own not among them, with one day as its bar."""
    one = timedelta(days=1)
    return one * len(venues.sessions(line.venue, closed + one, today - one)), one


def _watch(
    root: Path, archive: Mapping[Line, Sequence[Bar]], rates: Mapping[str, Decimal], symbol: str
) -> tuple[dict[str, Decimal | Unrated], dict[str, tuple[float, ...]]]:
    """What the gate reads of the book before a buy of the symbol: the pounds it controls per
    underlying, and the daily returns of the symbol and of the lines held."""
    from desk.balanced import switched_on  #: balanced imports this module

    held = {*book.positions(root), *switched_on(root)}  #: the holding's four, while it is on
    return day_money.exposure(root, archive, rates), moves(held, archive, symbol)
