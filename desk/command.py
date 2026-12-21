"""command - THE DESK'S DAY AS THE RUNNER ASKS FOR IT, until the supervisor does (his ruling,
#159). Three commands, each one line of answer and a code, 0 when all is well:

    python -m desk.running              ONE STEP of the desk now (running.step)
    python -m desk.running --preflight  the morning's pre-flight: READY, or what is not
    python -m desk.running --rehearse   a whole trading day lived again, the markets shut

All is kept in `desk` under the folder the environment names (KESTREL2_DATA); the doors:

THE PRICE STORE'S DOOR is the keeper's (`keeper.saved`): a round or a record reads the daily
bars as the keeper last kept them, and a venue's bars left a session short are refused.

THE DAY'S POUNDS PER DOLLAR (`rates`): the pound's last close in dollars before the day, from
the price store's alone; once a day's rate
is on the desk's record that one is given, so it is the same at every asking.

THE PRE-FLIGHT (`preflight`) asks what a morning step would and sends no order: his phone, by
one named message delivered, the Gateway, the kill switch and today's drill, the paper account
against the book, the bars of the session before, the pound, any halt. Its one line names each,
and is added to PREFLIGHTS, the newest last.

THE REHEARSAL (`rehearse`) lives the last session again, every five minutes of its day, on a
record of its own and at the real paper Gateway. It begins only on a day no market trades,
the real desk's kill switch off: an order it sends cannot fill, and the adapter cancels what
the broker did not fill. Its own book is empty: what the paper account holds or has resting
at the start is the account's, never sold, cancelled or moved. A step that fails is counted
and the next carries on; at the end whatever of the desk's is still working is cancelled. It
is GO only if each venue's round and the day's record were made, both daily messages written,
no check named the account, nothing was left working or filled, and the account is as found."""

from __future__ import annotations

import os
import re
from collections import deque
from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from functools import partial
from http.client import HTTPException
from pathlib import Path

from desk import (
    audit,
    bar_rounds,
    book,
    clearance,
    gateway,
    halt,
    keeper,
    kill,
    listing,
    messenger,
    paper,
    placing,
    pnl,
    rounds,
    running,
    running_notes,
    supervisor,
    venues,
)
from desk import conformance_tape as tape
from desk import day as days
from desk.command_parts import POUND as POUND
from desk.command_parts import POUND_LOG as POUND_LOG
from desk.command_parts import Found as Found
from desk.command_parts import rates as rates
from desk.lines import TRADED, Line
from desk.messenger_parts import SMTP, Mail
from desk.orders import Settings
from desk.running import ZOO_ON
from desk.running_notes import DAY, VENUES, Desk, Saved, _note
from desk.store import Bar
from desk.trading_hours import trading

ROOT, STORE, REHEARSALS = "desk", "store", "rehearsals"  #: folders, each inside the one before
CAPITAL = Decimal(234_000)  #: the paper desk's one capital, in pounds, until he rules another
FIRST, LAST, EVERY = time(5, 30), time(22), timedelta(minutes=5)  #: the runner's day, UK clock
NAMED = (
    audit.Unknown,
    OSError,
    HTTPException,
    ValueError,
    kill.Failed,
    messenger.Undelivered,
    paper.NotPaper,
)
RUN_SECONDS = 3300  #: a rehearsal's own limit: the runner ends it at 3600 s, its cancel unrun
#: The longest one step can take at the rehearsal's account: its orders' waits and the knock.
STEP_BOUND = paper.MAX_ORDERS * placing.SHUT_SECONDS + paper.SECONDS
USAGE = "python -m desk.running [--preflight | --rehearse]"
OPEN = "REHEARSAL NO-GO: not begun: {}."
GO = (
    "REHEARSAL GO: {:%a %d %b} lived again in {} steps at the paper Gateway ({} failed and the "
    "next carried on), no market trading: {} orders decided, {} of them sent to the broker and "
    "cancelled, none filled; the account left as found, the day's record made, {} messages "
    "written and none sent to his phone.{}"
)
UNSENT = " NO ORDER REACHED THE BROKER: this rehearsal does not prove the sending."


def _post(env: Mapping[str, str]) -> messenger.Post:
    """His phone. With no key in the environment, a door that says so at every message: the
    desk still works, and each step that owes him words fails, by name, until the key is set."""
    try:
        return messenger.telegram(env)
    except ValueError as missing:
        why = str(missing)

    def unsaid(_text: str) -> int:
        raise messenger.Undelivered(why)

    return unsaid


def _doors(env: Mapping[str, str], root: Path, now: datetime) -> tuple[messenger.Post, Mail | None]:
    """His phone, and (R-PAPER-28) behind it the email door if any SMTP_ setting is set."""
    post = _post(env)
    if not any(env.get(name, "").strip() for name in SMTP):
        return post, None
    mail = messenger.smtp(env)
    return messenger.with_mail(root, now, post, mail), mail


def _venues_apart(root: Path, home: Path, day: date) -> Saved:
    """The price store's door, one venue at a time: a venue the keeper refuses as Stale parks
    its own lines (its words noted once a day), and every other venue's lines are served."""
    try:
        return keeper.saved(home, day, lines=TRADED)
    except keeper.Stale:
        pass  #: some venue is unready: ask again a venue at a time to find which
    held: dict[Line, Sequence[Bar]] = {}
    parked: set[str] = set()
    for venue in sorted({line.venue for line in TRADED}):
        own = [line for line in TRADED if line.venue == venue]
        try:
            bars, quiet = keeper.saved(home, day, lines=own)
        except keeper.Stale as unready:
            at = datetime.combine(day, time(), UTC)
            _note(root, at, f"trouble {venue} not readied", str(unready))
            parked |= {line.symbol for line in own}
        else:
            held |= bars
            parked |= quiet
    return held, parked


def _desk(root: Path, post: messenger.Post, home: Path) -> Desk:
    """The real doors, with the desk's records at root; the keeper's stores are in home."""
    return Desk(
        root,
        Settings(CAPITAL),
        post,
        partial(rates, home),
        home / keeper.HOT,
        partial(_venues_apart, root, home),  #: the master's every traded line, a venue at a time
        paper.Door(paper.DESK),
        zoo=(root / ZOO_ON).exists(),  #: the zoo's paper switch, OFF unless its file is there
    )


def _phone(root: Path, env: Mapping[str, str], now: datetime) -> str:
    """His phone proved: the day's one named message through the one door, then read back from
    the delivery record. A door that refuses it, or a record without it, is Undelivered: NO-GO."""
    name = f"pre-flight {now:%Y-%m-%d}"
    words = f"PREFLIGHT {now:%a %d %b}: the desk's morning check reaches his phone."
    messenger.send(root, now, name, words, messenger.telegram(env))
    if not (told := [d for d in messenger.deliveries(root) if d.name == name]):
        raise messenger.Undelivered(f"no {name!r} on the delivery record")
    return f"{name!r} delivered, number {told[0].number}"


def _email(env: Mapping[str, str]) -> str:
    if not any(env.get(name, "").strip() for name in SMTP):
        return "no SMTP_ setting, his phone alone"
    messenger.smtp(env)  #: names each missing setting
    return "its settings are set"


def _knock(now: datetime, door: paper.Door) -> str:
    if not (known := gateway.known(now, door=door)):
        raise ConnectionError(known.words)
    return "it answered"


def _switch(root: Path, now: datetime) -> str:
    if on := book.killed(root):
        raise ValueError(f"{on}; no order goes until it is released")
    running._drill(root, now)
    return "off, and drilled today"


def _account(root: Path, now: datetime, door: paper.Door) -> str:
    found = clearance.check(root, now, door).found or ()
    if wide := clearance.account_wide(found):
        raise ValueError(f"it is not the desk's book: {'; '.join(wide)}")
    parked = sorted({line for f in found if (line := clearance.line_of(f))})
    return "it is the desk's book" + (f", but {', '.join(parked)} parked alone" if parked else "")


def _prices(desk: Desk, today: date) -> str:
    """The lines with a bar of the session before today, on each venue that trades today."""
    saved = desk.held(today)
    fits = [rounds._fit(saved, v, today) for v in VENUES if venues.sessions(v, today, today)]
    fit, out = sum(len(lines) for lines, _, _ in fits), [s for _, left, _ in fits for s in left]
    if not fits:
        return "no market trades today"
    if not fit:
        raise ValueError(f"no line has a bar of the session before, so no order would go: {out}")
    left = f" (left out, parked or stale: {', '.join(out)})"
    return f"{fit} lines to trade on" + left * bool(out)


def _pound(desk: Desk, today: date) -> str:
    """The day's dollar, kept on the desk's record so the US round reads it, not the archive;
    a pound that cannot be trusted is an error here and nothing is kept."""
    rate = desk.rates(today)
    book.record_rates(desk.root, today, rate)
    return f"a dollar is £{rate['USD']}, kept for the day from the price store"


THE_CODE = "the code"  #: the probe that proves the day trades on code the check passed on main


def _git(*words: str) -> tuple[int, str]:
    """One git question put to the code folder: its exit code and what it printed."""
    ended = supervisor.git(("git", *words))
    return ended.returncode, ended.stdout.rstrip()


def _code(root: Path, now: datetime) -> str:
    """The code is checked code: no file changed, and its commit on main (the train lands one
    only when its check passed). Else ValueError naming the files or the commit. The commit goes
    on the day's record, so each day says what it traded on."""
    _, changed = _git("status", "--porcelain", "--untracked-files=no")
    if changed:
        files = ", ".join(row[3:] for row in changed.splitlines())
        raise ValueError(f"changed since its commit: {files}")
    head = _git("rev-parse", "HEAD")[1]
    if _git("merge-base", "--is-ancestor", "HEAD", "origin/main")[0]:
        raise ValueError(f"commit {head[:10]} is not on main, so its check did not pass there")
    _note(root, now, "traded on commit", head)
    return f"commit {head[:10]} is on main, no file changed"


NOT_BUILT = "not built"  #: an item no one has built yet: named, never a reason to stop
UNBUILT = (
    "one SimCity world",
    "the rungs' known answers",
)
CANARY = "a canary bar across two sources"  #: the last session's closes beside a second source
SUMS = "the lines' checksums"  #: every price database checked whole: broken a NO-GO, busy NOT READY
JOB_RECORDS = (("the last deep run", "deep.record"), ("the quality record", "quality.record"))
#: each record the pre-flight reads -> its writer's folder in the data home ("" the home itself)
RECORD_HOMES = {"deep.record": ROOT, "quality.record": "", "trades": tape.RUNS_HOME}
CADENCE = timedelta(days=3)  #: how old a job record's run may be, so a weekend passes
RUN_AT = re.compile(r"(\d{4}-\d\d-\d\d)[ T](\d\d:\d\d)")  #: the UTC time a record's line carries


class Stale(ValueError):
    """A job record too old, or undated: NOT READY, never a NO-GO, and never a pass."""


class Simulated(ValueError):
    """A deep run red about the test itself alone: named, never a pass, and it halts no buying."""


SIMULATION = (
    "RED (SIMULATION): "  #: opens a deep line red about the test alone; a bare RED does not
)
DIED = "SIMCITY DIED"  #: a deep run that ended with no night: it proves nothing of the order path
PHONE = "his phone"  #: the probe that proves his phone, the one NO-GO a step asks again
UNHEARD = f"{PHONE}: {messenger.Undelivered.__name__}"  #: a key set, its message not taken
PREFLIGHT = "pre-flight"  #: who the pre-flight is when it halts buying, and lifts its own halt
CLEARED = "the pre-flight's NO-GO cause is gone"  #: why it lifts its own halt, READY or NOT
ORDER_TEST = "the order test"  #: stale or none: no buy till one has run
REDS = (
    *dict(JOB_RECORDS),
    UNHEARD,
    THE_CODE,
    ORDER_TEST,
    *(f"{n}: {audit.Broken.__name__}" for n in (SUMS, CANARY)),
)
CLEARS = (PHONE, ORDER_TEST, SUMS, CANARY, *dict(JOB_RECORDS))  #: all ready: its own halt lifts
PREFLIGHTS = "preflight.record"  #: every pre-flight's line, one a row, only ever added to


def _record(root: Path, file: str) -> str:
    """The last line of a record the desk's other jobs keep: "not run" if none, an error if red."""
    path = root / file
    last = ""
    if path.exists():
        with path.open(encoding="utf-8") as kept:
            last = next((row.strip() for row in reversed(deque(kept, 1))), "")
    if last.startswith("RED"):
        raise ValueError(last)
    return last or "not run"


def _fresh(root: Path, file: str, now: datetime) -> str:
    """The record's last line; `Stale` if its own run date (never the file's) is old or missing."""
    last = _record(root.parent / RECORD_HOMES[file], file)
    if last == "not run":
        return last
    when = RUN_AT.search(last)
    if when is None:
        raise Stale(f"no date on it: {last}")
    age = now - _at(when)
    if age > CADENCE:
        limit, hours = CADENCE // timedelta(hours=1), age.total_seconds() / 3600
        raise Stale(f"{hours:.0f} hours old, over its {limit}: {last}")
    return last


def _deep(root: Path, env: Mapping[str, str], now: datetime) -> str:
    """THE LAST DEEP RUN (his 21 Dec): red on the order path is an error, NO-GO, and so is every
    red line not opened SIMULATION. One red about the test alone is Simulated once his phone has
    it; if that run died, the last FINISHED one speaks for the order path. None within CADENCE,
    or that one red on the order path, is an error."""
    (_, file), _quality = JOB_RECORDS
    path = root.parent / RECORD_HOMES[file] / file
    lines = path.read_text("utf-8").splitlines() if path.exists() else []
    rows = [line.strip() for line in lines if line.strip()]
    if not rows or not rows[-1].startswith(SIMULATION):
        return _fresh(root, file, now)
    last, over = rows[-1], "no finished deep run speaks for the order path"
    finished = next((x for x in reversed(rows) if not x.startswith(SIMULATION + DIED)), "")
    if not finished.startswith(("SIMCITY GREEN", f"{SIMULATION}SIMCITY RED")):
        raise ValueError(f"{finished or over}. Since then: {last}")
    when = RUN_AT.search(finished)
    if when is None or now - _at(when) > CADENCE:
        raise ValueError(f"{over} in {CADENCE // timedelta(hours=1)} hours: {last}")
    said = f"SimCity is red about the test itself, not the order path, so buying goes on: {last}"
    if finished != last:
        said += f" The order path goes by the last finished run, of {when[1]} {when[2]} UTC."
    messenger.send(root, now, f"simulation red {now:%Y-%m-%d}", said, messenger.telegram(env))
    raise Simulated(said)


def _at(when: re.Match[str]) -> datetime:
    return datetime.fromisoformat(f"{when[1]}T{when[2]}").replace(tzinfo=UTC)


def _last(today: date) -> date:
    """The last session any venue traded before today."""
    before = today - timedelta(days=1)
    return max(venues.sessions(v, today - timedelta(days=14), before)[-1] for v in VENUES)


def _tested(root: Path, today: date) -> str:
    """The daily order test (conformance) was run on the last day a venue traded before today,
    or since, read from its tapes' names (trades-<market>-<day>-<hhmm>.csv). Else ValueError
    saying how old the newest is, or that there is none."""
    since = _last(today)
    tapes = (root.parent / RECORD_HOMES["trades"]).glob("trades-*-*-*.csv")
    newest = max((p.stem.split("-")[2] for p in tapes), default="")
    if not newest:
        raise ValueError("there is no conformance run on record")
    day = datetime.strptime(newest, "%Y%m%d").date()
    said = f"the newest conformance run is {(today - day).days} days old, of {day:%a %d %b}"
    if day < since:
        raise ValueError(f"{said}, none since {since:%a %d %b}")
    return said


def preflight(desk: Desk, env: Mapping[str, str], now: datetime) -> tuple[bool, str]:
    """THE MORNING'S PRE-FLIGHT: whether the desk is ready for today, and its one line. Each
    thing a morning step leans on is asked in turn and named, ready or not; none stops the next.
    The drill and the day's check go on the desk's record, as a step's would. No order is sent,
    and nothing is put right: that is a step's. A NO-GO (a red record, a broken price database,
    closes apart from a second source, his phone unheard, no order test since the last trading
    day) halts buying as the pre-flight; the next whose CLEARS pass lifts that halt alone, though
    another is NOT READY (O365: no key, a busy database, no second opinion), which halts none.
    A deep run red about the test alone is NOT READY too, its order path clear (_deep)."""
    today, root = now.date(), desk.root
    probes: tuple[tuple[str, Callable[[], object]], ...] = (
        (PHONE, lambda: _phone(root, env, now)),
        ("the email", lambda: _email(env)),
        ("the Gateway", lambda: _knock(now, desk.door)),
        ("the kill switch", lambda: _switch(root, now)),
        ("the paper account", lambda: _account(root, now, desk.door)),
        ("prices", lambda: _prices(desk, today)),
        ("the pound", lambda: _pound(desk, today)),
        (ORDER_TEST, lambda: _tested(root, today)),
        ("halts", lambda: halt.said(root, today) or "none in force"),
        (THE_CODE, lambda: _code(root, now)),
        (JOB_RECORDS[0][0], lambda: _deep(root, env, now)),
        (JOB_RECORDS[1][0], lambda: _fresh(root, JOB_RECORDS[1][1], now)),
        (SUMS, lambda: audit.whole(root.parent)),
        (CANARY, lambda: audit.canary(root.parent, _last(today))),
        *((name, lambda: NOT_BUILT) for name in UNBUILT),
    )
    ready, wrong, late, clear = list[str](), list[str](), list[str](), set[str]()
    for name, probe in probes:
        try:
            ready.append(f"{name}: {probe()}")
        except NAMED as why:
            wrong.append(f"{name}: {type(why).__name__}: {why}")
            late += [wrong[-1]] * isinstance(why, Stale | Simulated | audit.Unknown)
            clear |= {name} if isinstance(why, Simulated) else set()
    head = f"PREFLIGHT {today:%a %d %b}: "
    red = any(w.startswith(name) for w in wrong if w not in late for name in REDS)
    if red:  # the desk's own checks are red, or his phone unheard: no buy until they are not
        halt.call(root, now, f"the pre-flight is NO-GO: {'; '.join(wrong)}", PREFLIGHT, his=False)
    if clear | {said.partition(":")[0] for said in ready} >= set(CLEARS):
        for own in (called for called in halt.in_force(root) if called.by == PREFLIGHT):
            halt.lift(root, own, now, CLEARED, PREFLIGHT)
            ready.append(f"lifted the halt it {own.since}")
    halted = ", BUT NO BUY GOES: a halt is in force" * bool(halt.in_force(root))
    if wrong:
        fine, said = "; ".join(ready) or "nothing", "NO-GO" if red else f"NOT READY{halted}"
        line = f"{head}{said}. {'; '.join(wrong)}. Ready: {fine}."
    else:
        line = f"{head}READY{halted}. {'; '.join(ready)}."
    line = " ".join(line.splitlines())  #: an error's own line breaks never split the row
    with (root / PREFLIGHTS).open("a", encoding="utf-8") as kept:
        kept.write(f"{line}\n")
    return not wrong, line


def _moments(on: date) -> list[datetime]:
    """Every five minutes of the runner's day on a UK clock, in UTC, the first and last in."""
    first, last = (datetime.combine(on, at, venues.zone("LSE", on)) for at in (FIRST, LAST))
    return [(first + n * EVERY).astimezone(UTC) for n in range((last - first) // EVERY + 1)]


def _amiss(desk: Desk, on: date, left: Sequence[str], changes: Sequence[str]) -> list[str]:
    """What a rehearsed day left that a good day does not, each thing in words."""
    root, kept = desk.root, running_notes.notes(desk.root)
    done, told = {note.what for note in kept}, {d.name for d in messenger.deliveries(desk.root)}
    wrong = [
        f"{VENUES[venue]}'s round of orders was not made"
        for venue in VENUES
        if venues.sessions(venue, on, on) and running_notes.ORDERS.format(venue) not in done
    ]
    wrong += [note.words for note in kept if note.what == running_notes.UNCLEAN]
    daily = (messenger.MORNING.name, messenger.EVENING.name)
    wrong += [f"the {name} message was not written" for name in daily if f"{name} {on}" not in told]
    if [record.day for record in days.records(root)] != [on]:
        wrong.append("the day's record was not made")
    if fills := book.fills(root):
        wrong.append(f"an order FILLED, the markets shut: {[fill.order_id for fill in fills]}")
    if left or changes:
        wrong.append(f"the paper account is not as found; left working, now cancelled: {left}")
        wrong += changes
    return wrong


def _live(
    desk: Desk, moments: Sequence[datetime], clock: Callable[[], datetime]
) -> tuple[list[str], str, int]:
    """A step at each moment, as the day's: one that fails is named and the next carries on; the
    run stops, named apart from the failures, if a market comes near by the clock or its own time
    (RUN_SECONDS) is spent. Also the steps not run, which the tally never counts as passed."""
    failed, began = list[str](), clock()
    for n, at in enumerate(moments):
        if (clock() - began).total_seconds() + STEP_BOUND > RUN_SECONDS:
            return (
                failed,
                f"{at:%H:%M} UTC stopped, the rehearsal's {RUN_SECONDS} s were spent",
                len(moments) - n,
            )
        if near := trading(clock()):
            return failed, f"{at:%H:%M} UTC stopped, {' and '.join(near)} near", len(moments) - n
        try:
            running.step(desk, at)
        except Exception as fault:  # noqa: BLE001 - a failed step is the rehearsal's finding
            failed.append(f"{at:%H:%M} UTC {type(fault).__name__}: {str(fault) or repr(fault)}")
    return failed, "", 0


def _changes(found: Found, before: paper.Account, door: placing.Shut) -> list[str]:
    """How the account differs from as found; a stalled last read leaves it unproven, so NO-GO."""
    try:
        return found.changes(before, paper.whole(door))
    except NAMED as why:
        return [f"the account read after the run stalled: {why}"]


def _tally(total: int, failed: Sequence[str], stopped: str, unrun: int) -> str:
    """The steps that failed, named, and how many passed of all, those never run told apart."""
    named = [*failed, *filter(None, [stopped])]
    steps = f"; steps that failed: {', '.join(named)}" * bool(named)
    passed = f" ({total - unrun - len(failed)} of {total} steps passed"
    return f"{steps}{passed}{f', {unrun} not run' * bool(unrun)})"


def _ending(
    desk: Desk, on: date, now: datetime, found: Found, before: paper.Account, door: placing.Shut
) -> list[str]:
    """What the rehearsal's end found amiss: its working orders cancelled, one answer that
    names each order that ended and each refused, and the account read again."""
    cancels = placing.Paper(
        listing.read(TRADED, door), desk.root, lambda: now, door
    ).cancel_answer()
    wrong = _amiss(desk, on, cancels.ended, _changes(found, before, door))
    if cancels.refused:
        wrong.append(f"cancel refused for {list(cancels.refused)} ({cancels.why})")
    return wrong


def rehearse(
    root: Path, now: datetime, clock: Callable[[], datetime] = lambda: datetime.now(UTC)
) -> tuple[bool, str]:
    """THE REHEARSAL: the last session before today lived again, a step at each of its
    moments, on a new record under root and at the real paper Gateway; whether it is GO, and
    its one line. Not begun while the kill switch at root is on. Its book is empty: what the
    paper account holds or has working when it begins is the account's (Found), and is left
    as found. Not begun, either, while a market's session is open or opens within the longest
    run and an hour, or in its extended hours (desk.trading_hours); a run that finds one so
    stops at once.
    A step that fails is counted and the next carries on; then the desk's own orders still
    working are cancelled and the account is read again, whatever happened."""
    today = now.date()
    try:
        before = paper.whole(paper.Door(paper.DESK))
    except NAMED as why:
        return False, f"REHEARSAL NO-GO: the account read before the run stalled: {why}."
    open_now = trading(now)
    barred = (
        f"{' and '.join(open_now)} trade now, soon or just ended, and an order it sent could fill"
        * bool(open_now),
        book.killed(root) or "",
    )
    if any(barred):
        return False, OPEN.format("; ".join(filter(None, barred)))
    on = max(venues.sessions(venue, today - 9 * DAY, today - DAY)[-1] for venue in VENUES)
    said: list[str] = []

    def post(text: str) -> int:
        said.append(text)
        return len(said)

    moments = _moments(on)
    found = Found(
        frozenset(h.name for h in before.holdings if h.shares),
        frozenset(o.broker_id for o in before.orders),
    )
    door = placing.Shut(paper.DESK, found)  #: the account found is not the rehearsal's to see
    desk = _desk(root / REHEARSALS / f"{now:%Y%m%dT%H%M%S}", post, root.parent)
    desk = replace(desk, door=door, zoo=(root / ZOO_ON).exists())  #: the desk's switch, rehearsed
    failed, stopped, unrun = _live(desk, moments, clock)
    wrong = _ending(desk, on, now, found, before, door)
    if wrong:
        tally = _tally(len(moments), failed, stopped, unrun)
        return False, f"REHEARSAL NO-GO: {'; '.join(wrong)}{tally}"
    words = " ".join(note.words for note in running_notes.notes(desk.root))
    orders, sent = words.count(" shares done"), words.count(": the broker says ")
    counts = (on, len(moments), len(failed) + bool(stopped), orders, sent, len(said))
    return True, GO.format(*counts, UNSENT * (not sent))


def hourly(desk: Desk, now: datetime) -> None:
    """His hourly profit and loss (desk/pnl.py), told after a real step, not in a rehearsal."""
    today = now.date()

    def words() -> str:
        known = gateway.known(now, door=desk.door)  #: the Gateway's state is read first
        if since := running.down_since(desk.root, known, now):
            return pnl.down(now, since) + bar_rounds.zoo_hour(desk.root, now, down=True)
        daily = desk.held(today)[0]
        told = pnl.told(desk.root, desk.hot, daily, desk.rates(today), desk.room.capital, now)
        told += tape.told(
            desk.root.parent / tape.RUNS_HOME, now
        )  #: conformance's streak (his 3 Dec)
        return told + bar_rounds.zoo_hour(desk.root, now)  #: the zoo's hour, in this message alone

    messenger.hourly(desk.root, now, words, desk.post)


def main(
    argv: Sequence[str],
    env: Mapping[str, str] = os.environ,
    clock: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> int:
    """THE COMMAND LINE (USAGE): its one line of answer printed last, and 0 when all is well.
    A step that fails is its own error raised, so the code is not 0 and the error is said."""
    root, now = Path(env["KESTREL2_DATA"]) / ROOT, clock()
    if not root.is_absolute():
        raise SystemExit(f"KESTREL2_DATA names no whole path to a folder: {root.parent}")
    post, mail = _doors(env, root, now)
    desk = replace(_desk(root, post, root.parent), mail=mail)
    match argv:
        case []:
            running.step(desk, now)
            hourly(desk, now)
            good, line = True, f"STEP {now:%a %d %b %H:%M} UTC: done."
        case ["--preflight"]:
            good, line = preflight(desk, env, now)
        case ["--rehearse"]:
            good, line = rehearse(root, now, clock)
        case _:
            raise SystemExit(USAGE)
    print(line)  # noqa: T201 - the command's answer to whoever asked
    return int(not good)
