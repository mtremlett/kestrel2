"""watch - THE CRASH WATCH (EMG-01, EMG-03). Every five minutes, at every hour, whoever runs
the desk asks for one look. A look reads, in the one fast store, the newest five-minute bar of
every line it is given whose venue is trading (every line of the desk's, so every one it
holds, and the market's own with them) and measures each fall as the three emergencies
define it (desk/emergency.py). Then, at once:

- A CRASH raises a halt (desk/halt.py), and the send path sends no buy on any line. It is
  raised by any bar of the session the market is trading in, and of its last session unless
  that is read to have ended clear: so a fall made at the close, or one the desk slept
  through, still halts. While London is shut, New York's index line, if given, is read as the
  market on its own session's bars, and London's end lifts nothing while it raises. Only an
  end lifts it: the watch lifts its own halt once every market it reads (London, and New
  York's index line if given) has ended its last session clear of a crash, read at that
  session's very last bar when its closing auction is over. An end that cannot be read lifts
  nothing, and he is told so, once: New York's while a halt of the watch's waits on it.
- A BLACK SWAN: the same, with a halt that only he lifts. Read at the market's two newest
  bars while that halt stands, it is read twice (Look.cash): then go flat (desk/goflat.py)
  is called, his alone to lift, so the step's go-flat sells every position (STP-07), and he
  is told the sale is owed.
- AN EMERGENCY, one line's: the line is parked (desk/handpark.py), and he is told. The watch
  releases it once a session of the line's own, closed after it was parked, is read at its
  very last bar to have ended clear of an emergency. An end not read releases nothing.

THE WATCH'S HALTS FOLLOW THE MARKET, a crash's and a black swan's each on its own. One he
lifts while the market still raises it is called again at the next look, and he is told: his
lift holds once the market has ended a day clear. A way for his word to stand against the
market is not built. The record says who lifted each halt.

WHAT HE IS TOLD, through the desk's one voice, at any hour, each message once under its
name: each halt of the watch's while it stands, in the fall's own words (the halt's reason,
and so the record of why) with what was done and what was not; its lift, with every halt
still in force; each line's emergency, once a day. A standing halt is owed its message
whatever the market reads now, so one his phone's door did not take goes at the next look.
The desk's step gives a look no door: what is owed is put on the record as asked and given
back (Look.owed), and the step sends it after its trading. Given a door, every one owed is
tried, and the look names those not taken (Look.unsent).

THE CLOCK. A bar is read once it has ended. Five minutes in which a line did not trade have
no bar, so a line's newest bar of the session is its price for as long as its venue is heard
from: when the newest bar of any of its lines ended, or at its open. Past STALE of that no
line of the venue is read, and the market must be heard from itself. A line not read is
unread, with why, never calm. A market that is trading and cannot be read makes the watch
BLIND: he is told, once in each hour it lasts, and no halt is called for that alone. A look
remembers nothing, and is one of the desk's steps: one process at a time."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Mapping, Sequence
from contextlib import suppress
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

from desk import bars, emergency, goflat, halt, handpark, messenger, venues
from desk.bars import Five
from desk.broker import Broker
from desk.emergency import Fall, Level, Unread
from desk.lines import YARDSTICK, Line
from desk.store import Bar
from desk.trend import INDEX
from desk.venues import Hours

BAR = timedelta(minutes=5)
STALE = timedelta(minutes=15)  #: a venue, or the market, not heard from for longer is not read
BACK = timedelta(days=10)  #: the market's last session is looked for no further back
WATCH = "the crash watch"  #: who calls the watch's halts, and lifts its own
EARLY = "no bar of its own has ended this session"
PARK_STAMP = "%Y-%m-%d %H:%M"  #: the moment the watch parked a line, first in the row's why
PARK = (
    "DONE: the line is parked (parked.csv), so no rule buys it, until a session of its own is "
    "read to have ended clear of an emergency; an end not read releases nothing. A holding's "
    "stop rests at the broker as ever, and the rules' sales stand."
)
DONE = {
    Level.CRASH: (
        "DONE: a halt is in force, and no buy goes on any line. The watch lifts it once the "
        "market ends a day clear of a crash, and tells you."
    ),
    Level.BLACK_SWAN: (
        "DONE: a halt is in force that only you lift, and no buy goes on any line; lifted "
        "before the market has ended a day clear, the watch calls it again. Nothing is sold on "
        "one reading: read twice, go flat is called and every position is sold. The stops "
        "rest at the broker as ever."
    ),
}
TWICE = (
    "BLACK SWAN, READ TWICE: the market's two newest bars both say so. {} DONE: go flat is "
    "called, a halt only you lift, so the desk's step sells every line held whose venue is "
    "open, through the send path; the sale is owed, and each step says what it sold."
)
BLIND = (
    "THE CRASH WATCH IS BLIND: it cannot read the market. {}. No halt is called for that, "
    "and a crash now would not be seen. This is told once in each hour it lasts."
)
UNENDED = (
    "THE CRASH WATCH CANNOT READ HOW THE MARKET ENDED {}: its last five-minute bar is not in "
    "the store, or its daily closes are not whole. No halt of the watch's is lifted by it, "
    "and one is called only if a bar of that day in the store read a crash. Told once."
)
US_UNENDED = (
    "THE CRASH WATCH CANNOT READ HOW NEW YORK ({}) ENDED {}: its last five-minute bar is not in "
    "the store, or its daily closes are not whole. The watch's halt stands until New York ends a "
    "session read clear of a crash. Told once."
)
Owed = list[tuple[str, str]]  #: messages he is owed: each one's name, and its words
Door = Callable[[], Broker]  #: opens the broker only when a halt has to cancel its working buys


@dataclass(frozen=True)
class Look:
    """One look: every line given whose venue was trading, its fall read or why it was not."""

    at: datetime
    falls: tuple[Fall, ...]
    unread: Mapping[Line, str]  #: why no fall was read of a line: that line is not calm
    cash: bool = False  #: a black swan read twice while its halt stands: the sale's signal
    unsent: Mapping[str, str] = field(default_factory=dict)  #: owed, not taken: name, door's why
    owed: Mapping[str, str] = field(default_factory=dict)  #: each message owed: name, words

    @property
    def blind(self) -> str | None:
        """Why the market, trading, was not read. None when it was read, when no bar of its
        session could have ended yet, and when its venue is shut."""
        why = self.unread.get(YARDSTICK)
        return None if why == EARLY else why


def _ended(hot: Path, line: Line, session: Hours, now: datetime) -> list[Five]:
    """The line's bars of the session that had ended by now, oldest first."""
    until = min(now, session.auction)
    try:
        found = bars.five(hot, line, session.open, until)
    except LookupError:  #: the store never held a bar of the line: it has none
        return []
    return [bar for bar in found if bar.start + BAR <= until]


def _grave(line: Line, market: Sequence[Bar], bar: Five) -> Fall | None:
    """A market's fall at a bar of its line when it is a crash or a black swan; None when it
    is neither, and when the bar cannot be read: that raises nothing and confirms nothing."""
    try:
        fall = emergency.measure(line, market, bar)
    except Unread:
        return None
    return fall if fall.level is not None else None


def _unseen(daily: Mapping[Line, Sequence[Bar]], now: datetime) -> bool:
    """Whether the market is missing from the lines given while London trades: unreadable."""
    return YARDSTICK not in daily and venues.open_at(YARDSTICK.venue, now) is not None


def read(hot: Path, daily: Mapping[Line, Sequence[Bar]], now: datetime) -> Look:
    """WHAT ONE LOOK READS, and nothing done about it: the fall of each line given whose
    venue is trading at now, at its newest bar in the fast store at hot, or why it is unread.
    daily gives each line's daily bars from the price store, the market's among them."""
    if now.utcoffset() != timedelta(0) or _unseen(daily, now):
        raise ValueError(
            f"no look at {now:%Y-%m-%d %H:%M}: it needs a moment in UTC, and the market's "
            f"own bars ({YARDSTICK.symbol}) among the lines it is given"
        )
    trading = {line: hours for line in daily if (hours := venues.open_at(line.venue, now))}
    ended = {line: _ended(hot, line, hours, now) for line, hours in trading.items()}
    heard = {
        line: got[-1].start + BAR if got else trading[line].open for line, got in ended.items()
    }
    venue = {line.venue: max(heard[o] for o in heard if o.venue == line.venue) for line in heard}
    falls, unread, twice = [], {}, False
    for line, got in ended.items():
        own = line == YARDSTICK
        last = heard[line] if own else venue[line.venue]
        if min(now, trading[line].close) - last > STALE:
            whom = line.symbol if own else f"any line of {line.venue}"
            unread[line] = f"{line.symbol}: nothing heard of {whom} since {last:%H:%M} UTC"
        elif not got:
            unread[line] = EARLY
        else:
            try:
                falls.append(emergency.measure(line, daily[line], got[-1]))
            except Unread as why:
                unread[line] = str(why)
        if own and len(got) > 1:
            swans = [(fall := _grave(line, daily[line], bar)) and fall.level for bar in got[-2:]]
            twice = swans == [Level.BLACK_SWAN] * 2
    return Look(now, tuple(falls), unread, twice and YARDSTICK not in unread)


def _over(venue: str, since: datetime, now: datetime) -> list[Hours]:
    """A venue's sessions whose closing auctions fell from since up to now, oldest first."""
    days = (venues.hours(venue, day) for day in venues.sessions(venue, since.date(), now.date()))
    return [hours for hours in days if since <= hours.auction < now]


def _end(hot: Path, line: Line, daily: Sequence[Bar], session: Hours) -> Fall | None:
    """A line's fall as a session of its own ended: at its very last bar, the one that ended
    at the close. None when that bar is not in the store or cannot be read: an end unread,
    which is neither an emergency nor clear of one."""
    got = _ended(hot, line, session, session.auction)
    if not got or got[-1].start + BAR != session.close:
        return None
    try:
        return emergency.measure(line, daily, got[-1])
    except Unread:  #: said above: neither a crash nor clear
        return None


def _markets(daily: Mapping[Line, Sequence[Bar]]) -> list[Line]:
    """The markets the watch reads: London's, and New York's index line when it is given."""
    return [line for line in daily if line == YARDSTICK or line.symbol == INDEX["US"]]


def _ends(
    hot: Path, daily: Mapping[Line, Sequence[Bar]], now: datetime
) -> list[tuple[Line, Hours, Fall | None]]:
    """How each market the watch reads ended its last session by now: None where unread."""
    return [
        (line, last, _end(hot, line, daily[line], last))
        for line in _markets(daily)
        for last in _over(line.venue, now - BACK, now)[-1:]
    ]


def _clear(hot: Path, market: Sequence[Bar], session: Hours) -> bool:
    """Whether the market ended the session clear of a crash, as read: unread is not clear."""
    end = _end(hot, YARDSTICK, market, session)
    return end is not None and end.level is None


def _raised(hot: Path, daily: Mapping[Line, Sequence[Bar]], now: datetime) -> list[Fall]:
    """WHAT RAISES A HALT at a moment: the gravest fall the market read at any bar of its
    last session, unless that is read to have ended clear, and of the session it is trading
    in; while London is shut, New York's index line's, of the session it trades in, if given.
    A reading within a day raises, however late it is looked at, or stale."""
    london = venues.open_at(YARDSTICK.venue, now)
    sessions = [
        (YARDSTICK, last)
        for last in _over(YARDSTICK.venue, now - BACK, now)[-1:]
        if YARDSTICK in daily and not _clear(hot, daily[YARDSTICK], last)
    ]
    sessions += [(YARDSTICK, london)] if london else []
    us = [] if london else [line for line in _markets(daily) if line != YARDSTICK]
    sessions += [(line, hours) for line in us if (hours := venues.open_at(line.venue, now))]
    falls = []
    for line, session in sessions:
        grave = [
            f for bar in _ended(hot, line, session, now) if (f := _grave(line, daily[line], bar))
        ]
        falls += [max(grave, key=lambda fall: fall.level is Level.BLACK_SWAN)] if grave else []
    return falls


def _lift(root: Path, ends: Sequence[tuple[Line, Hours, Fall]], now: datetime) -> Owed:
    """THE WATCH LIFTS ITS OWN crash halts when every market's last session ended clear of a
    crash: those called in none of the markets' sessions since, as of the last of those ends,
    whenever the look comes. So a halt called while London or New York trades waits for that
    session's own end. A halt that is his alone, a black swan's, is never the watch's to lift.
    Given back: each lift's message, which says every halt still in force too."""
    told, (_, at, newest) = [], max(ends, key=lambda end: end[1].auction)
    said = " ".join(end.words() for _, _, end in ends)
    for called in halt.in_force(root):
        trading = ((venues.open_at(line.venue, called.at), last) for line, last, _ in ends)
        since = any(then and then.auction > last.auction for then, last in trading)
        if called.by == WATCH and not called.his and not since:
            why = f"{WATCH}: the market ended {newest.on} clear of a crash. {said}"
            lifted = halt.lift(root, called, max(at.auction, called.at), why, by=WATCH)
            words = " ".join(h.words(now.date()) for h in (lifted, *halt.in_force(root)))
            told.append((f"watch {called.at:%Y-%m-%d %H:%M} lifted", words))
    return told


def _call(root: Path, fall: Fall, now: datetime, door: Door | None) -> None:
    """THE MARKET'S FALL HALTS ALL BUYING: a halt of the watch's is called, his alone to lift
    for a black swan, unless one of its kind stands already. Given a door to the broker, the
    halt also cancels the buys working there (halt.stop, R-MONEY-54)."""
    his = fall.level is Level.BLACK_SWAN
    if any(h.by == WATCH and h.his == his for h in halt.in_force(root)):
        return
    if door is None:
        halt.call(root, now, fall.words(), by=WATCH, his=his)
    else:
        halt.stop(root, door(), now, fall.words(), by=WATCH, his=his)


def _halts(
    root: Path, hot: Path, daily: Mapping[Line, Sequence[Bar]], now: datetime, door: Door | None
) -> Owed:
    """THE MARKET'S HALTS, PUT RIGHT: every market's last session ended clear lifts, unless
    New York's index line raises one now; London's end unread is said, New York's while a
    halt of the watch's waits on it, and what raises a halt calls one. Given back: what he is
    owed for it."""
    owed: Owed = []
    ends, raised = _ends(hot, daily, now), _raised(hot, daily, now)
    clear = [(line, last, end) for line, last, end in ends if end and end.level is None]
    blind = YARDSTICK not in daily  #: London's end unread: it lifts nothing
    if (
        not blind
        and len(clear) == len(_markets(daily))
        and all(f.line == YARDSTICK for f in raised)
    ):
        owed += _lift(root, clear, now)
    held = any(called.by == WATCH and not called.his for called in halt.in_force(root))
    for line, last, end in ends:
        day, unread = last.close.date(), end is None and now - last.auction > STALE
        if unread and line == YARDSTICK:
            owed.append((f"watch {day} end unread", UNENDED.format(day)))
        elif unread and held:
            said = US_UNENDED.format(line.symbol, day)
            owed.append((f"watch {day} {line.symbol} end unread", said))
    for last in _over(YARDSTICK.venue, now - BACK, now)[-1:] if blind else []:
        if now - last.auction > STALE:
            owed.append(
                (f"watch {last.close.date()} end unread", UNENDED.format(last.close.date()))
            )
    for fall in raised:
        _call(root, fall, now, door)
    return owed


def _unpark(root: Path, hot: Path, daily: Mapping[Line, Sequence[Bar]], now: datetime) -> None:
    """A LINE THE WATCH PARKED IS RELEASED once a session of its own, its closing auction
    after the line was parked, is read to have ended clear of an emergency. An end unread
    releases nothing, and a line not among those given stays parked: its end is not read."""
    lines, clear = {line.symbol: line for line in daily}, []
    for symbol, why in handpark.held(root, WATCH).items():
        line = lines.get(symbol)
        if line is None:  #: its end is not read here: it stays parked
            continue
        since = datetime.strptime(why[:16], PARK_STAMP).replace(tzinfo=UTC)
        ends = (_end(hot, line, daily[line], day) for day in _over(line.venue, since, now))
        if any(end is not None and end.level is None for end in ends):
            clear.append(symbol)
    handpark.release(root, WATCH, clear)


def _tell(root: Path, now: datetime, owed: Owed, post: messenger.Post | None) -> dict[str, str]:
    """Each message owed tried at his phone, and those it did not take with why; given no
    door, all of them only put on the record as asked."""
    if post is None:
        with suppress(sqlite3.Error):
            messenger.ask(root, now, dict(owed))
        return {}
    unsent = {}
    for name, words in owed:
        try:
            messenger.send(root, now, name, words, post)
        except messenger.Undelivered as refused:  #: asked again at the next look, and named
            unsent[name] = str(refused)
    return unsent


def look(
    root: Path,
    hot: Path,
    daily: Mapping[Line, Sequence[Bar]],
    now: datetime,
    post: messenger.Post | None,
    door: Door | None = None,
) -> Look:
    """ONE LOOK, AND WHAT IT CALLS FOR, DONE AT ONCE: the desk's records at root, the fast
    store at hot, each line's daily bars, the moment in UTC and the door to his phone. The
    halts are lifted and called before he is told anything, so a door that is down stops no
    halt; every message owed is tried, and one it did not take stays asked on the record and
    is named in the look given back. With no door to his phone each is only asked, and a record
    that cannot be written holds back no round: the step asks again after it, aloud.
    A door to the broker, if given, lets a halt called cancel the buys working there."""
    seen = read(hot, daily, now)
    owed = _halts(root, hot, daily, now, door)
    standing = [called for called in halt.in_force(root) if called.by == WATCH]
    for called in standing:
        level = Level.BLACK_SWAN if called.his else Level.CRASH
        name = f"watch {called.at:%Y-%m-%d %H:%M} {level.name}"
        owed.append((name, f"{called.why} {DONE[level]}"))
    _unpark(root, hot, daily, now)
    cash = seen.cash and any(called.his for called in standing)
    for fall in sorted(seen.falls, key=lambda fall: not fall.market):
        if fall.line == YARDSTICK and cash:
            why = f"{WATCH}, read twice: {fall.words()}"
            flat = goflat.called(root) or halt.call(root, now, why, by=goflat.BY)
            owed.append(
                (f"watch {flat.at:%Y-%m-%d %H:%M} BLACK_SWAN twice", TWICE.format(fall.words()))
            )
        elif not fall.market and fall.level is not None:
            name = f"watch {fall.on} {fall.line.symbol} EMERGENCY"
            handpark.park(root, fall.line.symbol, WATCH, f"{now:{PARK_STAMP}} {fall.words()}")
            owed.append((name, f"{fall.words()} {PARK}"))
    if seen.blind:
        owed.append((f"watch {now:%Y-%m-%d %H}h blind", BLIND.format(seen.blind)))
    return replace(seen, cash=cash, unsent=_tell(root, now, owed, post), owed=dict(owed))
