"""command - THE DESK'S DAY AS THE RUNNER ASKS FOR IT (his ruling, #159). Three commands, each
one line of answer and a code, 0 when all is well:

    python -m desk.running              ONE STEP of the desk now (running.step)
    python -m desk.running --preflight  the morning's pre-flight: READY, or what is not
    python -m desk.running --rehearse   a whole trading day lived again, the markets shut

All is kept in `desk` under KESTREL2_DATA. The doors: the price store (`keeper.saved`), the
pounds per dollar (`rates`), and the pre-flight (`preflight`): no order, a check of his phone,
the Gateway, the kill switch, the account against the book, the bars and the pound (on paper
a red warns and stops no buy, O848). THE REHEARSAL (`rehearse`) lives the last session again
on its own record, at the paper Gateway, only on a day no market trades: nothing it sends can
fill, and the account's holdings and orders are never sold, cancelled or moved."""

from __future__ import annotations

import csv
import json
import os
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from datetime import UTC, date, datetime, time, timedelta
from functools import partial
from http.client import HTTPException
from pathlib import Path
from zlib import crc32

from desk import (
    audit,
    bar_rounds,
    book,
    clearance,
    doubt,
    gateway,
    halt,
    intraday,
    keeper,
    keeper_live,
    kill,
    listing,
    live,
    messenger,
    paper,
    placing,
    pnl,
    reports,
    rounds,
    running,
    running_notes,
    running_say,
    supervisor,
    tickets,
    venues,
)
from desk import conformance_tape as tape
from desk import day as days
from desk.bars_read import one_pass
from desk.command_names import CAPITAL as CAPITAL
from desk.command_names import PREFLIGHTS as PREFLIGHTS
from desk.command_names import ROOT as ROOT
from desk.command_parts import POUND as POUND
from desk.command_parts import POUND_LOG as POUND_LOG
from desk.command_parts import Found as Found
from desk.command_parts import rates as rates
from desk.lines import TRADED, Line
from desk.messenger_parts import SMTP, Mail
from desk.orders import Settings
from desk.running import ZOO_ON
from desk.running_notes import DAY, TROUBLE, VENUES, Desk, Saved, _note, soaking
from desk.running_parts import order_test_leftovers
from desk.store import Bar
from desk.trading_hours import HOUR, trading

STORE, REHEARSALS = "store", "rehearsals"  #: folders, each inside the one before
FIRST, LAST, EVERY = time(5, 30), time(22), timedelta(minutes=5)  #: the runner's day, UK clock
TICKETS_DUE = time(7)  #: the London hour the night's hand-over should have written the tickets by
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
    """His phone; with no key set, a door that fails by name at every message he is owed."""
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


def _clock() -> datetime:
    """The time now, as the desk's one clock gives it."""
    return datetime.now(UTC)


def _not_yet_shut(venue: str, missing: tuple[date, ...], now: datetime) -> bool:
    """Whether a venue lacks only its last session, whose closes the review still waits for."""
    return len(missing) == 1 and now < venues.hours(venue, missing[0]).auction + keeper.HELD


def _venues_apart(root: Path, home: Path, clock: Callable[[], datetime], day: date) -> Saved:
    """The price store's door, one venue at a time: a venue the keeper refuses as Stale parks
    its own lines (its words noted once a day), and every other venue's lines are served.
    A venue whose only missing session has not yet had its closes due parks with no note."""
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
            if not _not_yet_shut(venue, unready.missing, clock()):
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
        partial(_venues_apart, root, home, _clock),  #: the master's traded lines, a venue at a time
        paper.Door(paper.DESK),
        fresh=partial(
            keeper_live.asked_for_round,
            home / keeper.HOT,
            ask=live.minutes(home, home / keeper.HOT, clients=live.INTRADAY_CLIENTS),
            clock=_clock,
        ),
        clock=_clock,
        rules=soaking(root, intraday.RULES),
        zoo=(root / ZOO_ON).exists(),  #: the zoo's paper switch, OFF unless its file is there
    )


def _phone(root: Path, env: Mapping[str, str], now: datetime) -> str:
    """His phone proved: today's message sent and read back from its record, else NO-GO."""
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
    cleared = order_test_leftovers(root, now)  # the desk step's own clear-up, asked first
    found = clearance.check(root, now, door).found or ()
    if wide := clearance.account_wide(found):
        raise ValueError(f"it is not the desk's book: {'; '.join(wide)}")
    parked = sorted({line for f in found if (line := clearance.line_of(f))})
    said = "it is the desk's book" + (f", but {', '.join(parked)} parked alone" if parked else "")
    return said + (f"; cleared first: {'; '.join(cleared)}" if cleared else "")


def _prices(desk: Desk, today: date) -> str:
    """The lines with a bar of the session before today, on each venue that trades today."""
    saved = desk.held(today)
    opens = [v for v in VENUES if venues.sessions(v, today, today)]
    fits = [rounds._fit(saved, v, today) for v in opens]
    bare = [VENUES[v] for v, (lines, _, _) in zip(opens, fits, strict=True) if not lines]
    if bare and len(bare) < len(opens):
        raise Stale(f"no line has a bar of the session before in {' or '.join(bare)}")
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
    """Checked code: no file changed, its commit on main and the day's record; else ValueError."""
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
UNBUILT = ("one SimCity world",)
RUNG_ANSWERS = "the rungs' known answers"  #: read from the ladder's kept record of its last run
ANSWERS_KEPT = Path("judge", "known_answers.jsonl")  #: that record, under the data home
ANSWERS_FRESH = timedelta(hours=24)  #: an older run is named as not run
CANARY = "a canary bar across two sources"  #: the last session's closes beside a second source
SUMS = "the lines' checksums"  #: every price database checked whole: broken a NO-GO, busy NOT READY
QUALITY = "the quality record"  #: the nightly price check's, the one of these that can halt
#: Each nightly record told here. A red SimCity night is TOLD, never a halt (his 27 Dec 2026).
JOB_RECORDS = (("the last deep run", "deep.record"), (QUALITY, "quality.record"))
#: each record the pre-flight reads -> its writer's folder in the data home ("" the home itself)
RECORD_HOMES = {"deep.record": ROOT, "quality.record": "", "trades": tape.RUNS_HOME}
UNCHECKED = "prices unchecked for over one trading day"
CADENCE = timedelta(days=3)  #: how old a job record's run may be, so a weekend passes
RUN_AT = re.compile(r"(\d{4}-\d\d-\d\d)[ T](\d\d:\d\d)")  #: the UTC time a record's line carries


#: A run that judged nothing (O656, O753): a night dead of a named fault of the machine, never of an
#: order's; or a price check whose every line is the broker's silence, never another refusal of his.
MACHINE = "PermissionError|TimeoutError|BrokenProcessPool"
UNHEARD_BAR = r"\S+: no 1d bars heard in \d+ s of asking|the broker was not asked for [^;]*"
MUTE = (
    r"\S+ \S+: the broker gave no bar to check against: "
    rf"Refused\(reason=['\"](?:{UNHEARD_BAR})['\"], holds_none=False\)"
)
#: an age or a run's time in a red's words: no part of what makes two of them one cause
AGE = re.compile(r"\d+ (hours|days) (old|ago)|\d{4}-\d\d-\d\d[ T]\d\d:\d\d(Z| UTC)?")
NO_VERDICT = re.compile(
    rf"RED: (SIMCITY DIED, [-\d]+ [:\d]+ UTC: ({MACHINE}): .*|{MUTE}(; {MUTE})*( at \S+)?)"
)
#: Told, a green verdict behind it: one newer than the pre-flight's halt ends it.
HARMLESS = re.compile(
    r"[^:]+: Stale: \d+ hours old with no verdict, last green ([-\d]+ [:\d]+) UTC"
)


class Stale(ValueError):
    """A job record too old, undated or with no verdict: NOT READY, never a NO-GO or a pass."""


PHONE = "his phone"  #: the probe that proves his phone, the one NO-GO a step asks again
UNHEARD = f"{PHONE}: {messenger.Undelivered.__name__}"  #: a key set, its message not taken
HALTS_TOLD = "halts"  #: what the pre-flight says of halts, told after it lifts its own
PREFLIGHT = "pre-flight"  #: who the pre-flight is when it halts buying, and lifts its own halt
CLEARED = "the pre-flight's NO-GO cause is gone"  #: why it lifts its own halt, READY or NOT
WARNED = "on paper the pre-flight warns and never halts"  #: why it lifts one a red still stands on
WARNS = ", A RED CHECK ONLY WARNS ON PAPER"  #: said in the line's head, where NO-GO would be
RED_TOLD = "PAPER WARNING, the pre-flight stops no buying: {}"  #: a red, to his phone
NOTES_KEPT = "the note of a red to his phone"  #: named as one more red when it cannot be kept
ORDER_TEST = "the order test"  #: stale or none: no buy till one has run
REDS = (
    QUALITY,
    UNHEARD,
    THE_CODE,
    ORDER_TEST,
    *(f"{n}: {audit.Broken.__name__}" for n in (SUMS, CANARY)),
)
CLEARS = (PHONE, ORDER_TEST, SUMS, CANARY, QUALITY)  #: ready or HARMLESS lifts


def _record(root: Path, file: str) -> str:
    """The last line of a record the desk's other jobs keep: "not run" if none, an error if its
    last verdict is red, `Stale` if only runs with none (NO_VERDICT) follow a green one."""
    path, rows = root / file, list[str]()
    if path.exists():
        with path.open(encoding="utf-8") as kept:
            rows = [said for row in kept if (said := row.strip())]
    last = rows[-1] if rows else "not run"
    judged = next((row for row in reversed(rows) if not NO_VERDICT.fullmatch(row)), "")
    if judged.startswith("RED"):  #: never hidden by a later run that died
        raise ValueError(judged if judged == last else f"{judged} No verdict since: {last}")
    if last.startswith("RED"):
        raise Stale(last, judged)
    return last


def _run_at(line: str) -> datetime | None:
    """The UTC time a record's line carries, None if it carries none."""
    when = RUN_AT.search(line)
    return when and datetime.fromisoformat(f"{when[1]}T{when[2]}").replace(tzinfo=UTC)


def _unchecked(file: str, green: datetime | None, now: datetime) -> bool:
    """Whether the prices' last green check is older than one ended session: an error that halts."""
    if file != "quality.record" or green is None:
        return file == "quality.record"
    days = {(v, d) for v in VENUES for d in venues.sessions(v, green.date(), now.date())}
    return len({d for v, d in days if green < venues.hours(v, d).auction <= now}) > 1


def _unjudged(file: str, last: str, green: str, now: datetime) -> ValueError:
    """What a run with no verdict is, the last green's age told: `Stale`, or an error."""
    if (ran := _run_at(last)) is None:
        return ValueError(f"no date on it: {last}")
    if at := _run_at(green):
        seen = f"last green {at:%Y-%m-%d %H:%M} UTC, {(now - at) / HOUR:.0f} hours ago"
    else:
        seen = "never a green on file"
    said = f"{(now - ran) / HOUR:.0f} hours old with no verdict, {seen}: {last}"
    return ValueError(f"{UNCHECKED}: {said}") if _unchecked(file, at, now) else Stale(said)


def _fresh(root: Path, file: str, now: datetime) -> str:
    """The record's last line; `Stale` if its own run date (never the file's) is old or missing."""
    try:
        last = _record(root.parent / RECORD_HOMES[file], file)
    except Stale as dead:
        raise _unjudged(file, dead.args[0], dead.args[1], now) from dead
    if last == "not run":
        return last
    if (at := _run_at(last)) is None:
        raise Stale(f"no date on it: {last}")
    if _unchecked(file, at, now):
        raise ValueError(f"{UNCHECKED}: {(now - at) / HOUR:.0f} hours old: {last}")
    if now - at > CADENCE:
        raise Stale(f"{(now - at) / HOUR:.0f} hours old, over its {CADENCE // HOUR}: {last}")
    return last


def _rungs(root: Path, now: datetime) -> str:
    """The rungs' known answers, last kept run: `Stale`, never a halt, if none, old or one wrong."""
    kept = _record(root.parent / ANSWERS_KEPT.parent, ANSWERS_KEPT.name)
    if kept == "not run":
        raise Stale("not run: no kept run of the known answers")
    last = json.loads(kept)
    ran = datetime.fromisoformat(last["ran"])
    if not timedelta(0) <= now - ran < ANSWERS_FRESH:
        raise Stale(f"not run in the last day, last {ran:%Y-%m-%d %H:%M} UTC")
    if last["faults"]:
        raise Stale(f"a planted answer is wrong: {'; '.join(last['faults'])}")
    return f"run {ran:%Y-%m-%d %H:%M} UTC, every planted answer right"


def _last(today: date) -> date:
    """The last session any venue traded before today."""
    return max(venues.sessions(v, today - 14 * DAY, today - DAY)[-1] for v in VENUES)


def _tested(root: Path, today: date) -> str:
    """Each market's newest clean order test, by tape name (trades-<market>-<day>-<hhmm>.csv).
    ValueError names each market with none on or since its own last session before today."""
    runs, taken, missed = root.parent / RECORD_HOMES["trades"], list[str](), list[str]()
    for market, venue in tape.MARKETS.items():
        since = venues.sessions(venue, today - 14 * DAY, today - DAY)[-1]
        made = [p.stem.split("-")[2] for p in runs.glob(f"trades-{market}-*-*.csv")]
        if not made:
            missed.append(f"there is no conformance run on record in {VENUES[venue]}")
            continue
        day = datetime.strptime(max(made), "%Y%m%d").date()
        said = f"the newest conformance run is {(today - day).days} days old, of {day:%a %d %b}"
        late = f", none since {since:%a %d %b}" * (day < since)
        (missed if late else taken).append(f"{said}{late} in {VENUES[venue]}")
    if missed:
        raise ValueError(" and ".join(missed))
    return " and ".join(taken)


def _tickets(root: Path, now: datetime) -> str:
    """Whether the judged strategies' tickets can buy today, by the tickets' own rule: a file of
    the board's last close and no no-buys reason; yesterday's missing until the due hour is still
    due, and from it not ready (the hand-over failed). Else Stale (never a halt) with both days."""
    today = now.date()
    before, wanted = tickets._closes(today)[-2:]
    try:
        given = tickets.handed(root)
    except ValueError as why:
        raise Stale(f"the file cannot be read, the close wanted {wanted}: {why}") from why
    if given.day is None:
        return "none handed"
    if (given.day, wanted) == (before, today - DAY):
        clock = now.astimezone(venues.zone("LSE", today)).time()
        if clock < TICKETS_DUE or not any(venues.sessions(v, today, today) for v in VENUES):
            return f"still due: on file {given.day}, wanted {wanted}: none buys till it arrives"
        raise Stale(
            f"the hand-over had not written the close of {wanted} by {TICKETS_DUE:%H:%M} London,"
            f" on file {given.day}: none buys"
        )
    if given.day != wanted:
        raise Stale(f"decided on the close of {given.day}, the close wanted {wanted}: none buys")
    if given.no_buys:
        raise Stale(f"of the close of {given.day}, but no buys: {given.no_buys}")
    named = "; ".join(_lines(t) for t in given.tickets) or "no strategy"
    return f"of the close of {given.day}: {named}"


def _lines(one: tickets.Ticket) -> str:
    """One strategy's ticket as the pre-flight says it: its lines, or "no line"; a strategy whose
    own prices were late says its lines with the older close they are of, and none bought."""
    lines = ", ".join(one.symbols) or "no line"
    if one.late is None:
        return f"{one.strategy}: {lines}"
    late = f"its own prices were late, its lines are those of {one.late}, none bought"
    return f"{one.strategy}: {lines}, {late}"


def halts(name: str, why: Exception) -> bool:
    """Whether a probe's error halts buying: one of REDS, never a Stale or Unknown one (O365)."""
    late = isinstance(why, Stale | audit.Unknown)
    return not late and f"{name}: {type(why).__name__}: {why}".startswith(REDS)


def _asked(name: str, probe: Callable[[], object], ready: list[str], wrong: list[str]) -> bool:
    """Ask one probe, answer to `ready` or error to `wrong`, a halting one first: does it halt?"""
    try:
        said = probe()
        if said == "not run" and name in dict(JOB_RECORDS):  # not on file is never ready
            raise Stale("not run: a record not on file is never ready")
        ready.append(f"{name}: {said}")
    except NAMED as why:
        red = halts(name, why)
        wrong.insert(0 if red else len(wrong), f"{name}: {type(why).__name__}: {why}")
        return red
    return False


def on_paper(desk: Desk, wrong: Sequence[str]) -> bool:
    """Whether a red only warns (O848): the desk's door is the paper Gateway's own, no other kind,
    and no probe found a live account behind it. Anything else is judged as real money: it halts.
    A Gateway that does not answer leaves it true, safely: no order can go through a silent door,
    and once it speaks each conversation there names its account first, refused unless paper
    (paper.only)."""
    live = any(f": {paper.NotPaper.__name__}: " in said for said in wrong)
    return type(desk.door) is paper.Door and not live


def _short(red: str) -> str:
    """A red for his phone: its name, its first finding and, past one, how many there are."""
    first, *more = red.split("; ")
    first = first if len(first) <= 150 else f"{first[:147]}..."
    return f"{first} ({len(more) + 1} in all)" if more else first


def _tell(root: Path, now: datetime, reds: Sequence[str], green: bool) -> list[str]:
    """On paper, what the reds leave: a red price check's findings kept for the day's buys
    (doubt.ask) until a green one, and a note of each cause for his phone, once a day. What cannot
    be kept is given back, one more red."""
    found = [red for red in reds if red.startswith(QUALITY)]
    keeps = [partial(doubt.keep, root, now.date(), said) for said in found or [""] * green]
    for red in reds:
        what = (
            f"{TROUBLE} pre-flight {red.partition(':')[0]} {crc32(AGE.sub('', red).encode()):08x}"
        )
        keeps.append(partial(_note, root, now, what, RED_TOLD.format(_short(red))))
    failed = list[str]()
    for keep in keeps:
        try:
            keep()
        except (OSError, ValueError, csv.Error) as lost:
            failed.append(f"{NOTES_KEPT}: {type(lost).__name__}: {lost}")
    return list(dict.fromkeys(failed))


def _judge(desk: Desk, now: datetime, ready: list[str], wrong: list[str], reds: int) -> str:
    """What the reds, the first of `wrong`, do, and the verdict in words. On paper each is told to
    his phone and no halt of the pre-flight's stands; else they halt buying, and the next
    pre-flight whose CLEARS pass lifts that halt alone."""
    root, warns = desk.root, on_paper(desk, wrong)
    red = bool(reds) and not warns
    if red:  # the desk's own checks are red, or his phone unheard: no buy until they are not
        halt.call(root, now, f"the pre-flight is NO-GO: {'; '.join(wrong)}", PREFLIGHT, his=False)
    if warns:
        wrong[reds:reds] = _tell(root, now, wrong[:reds], any(r.startswith(QUALITY) for r in ready))
    greens = {said.partition(":")[0]: now for said in ready}
    greens |= {
        w.partition(":")[0]: on for w in wrong if (m := HARMLESS.match(w)) and (on := _run_at(m[1]))
    }
    for own in (called for called in halt.in_force(root) if called.by == PREFLIGHT):
        clear = not reds and all(name in greens and greens[name] >= own.at for name in CLEARS)
        if clear or warns:
            halt.lift(root, own, now, CLEARED if clear else WARNED, PREFLIGHT)
            ready.append(f"lifted the halt it {own.since}")
    return "NO-GO" if red else f"NOT READY{WARNS * bool(reds)}"


def preflight(desk: Desk, env: Mapping[str, str], now: datetime) -> tuple[bool, str]:
    """THE MORNING'S PRE-FLIGHT: each thing a step leans on asked and named in one line, no order
    sent. What a red one (`halts`) does is `_judge`'s."""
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
        ("the tickets", lambda: _tickets(root, now)),
        (HALTS_TOLD, lambda: HALTS_TOLD),  #: its place in the line, told once any lift is done
        (THE_CODE, lambda: _code(root, now)),
        *((name, partial(_fresh, root, file, now)) for name, file in JOB_RECORDS),
        (SUMS, lambda: audit.whole(root.parent)),
        (CANARY, lambda: audit.canary(root.parent, _last(today))),
        *((name, lambda: NOT_BUILT) for name in UNBUILT),
        (RUNG_ANSWERS, lambda: _rungs(root, now)),
    )
    ready, wrong = list[str](), list[str]()
    reds = sum([_asked(name, probe, ready, wrong) for name, probe in probes])
    head = f"PREFLIGHT {today:%a %d %b}: "
    verdict = _judge(desk, now, ready, wrong, reds)
    told, at = list[str](), ready.index(f"{HALTS_TOLD}: {HALTS_TOLD}")
    _asked(HALTS_TOLD, lambda: halt.said(root, today) or "none in force", told, wrong)
    ready[at : at + 1] = told
    halted = ", BUT NO BUY GOES: a halt is in force" * bool(halt.in_force(root))
    if wrong:
        fine, said = "; ".join(ready) or "nothing", verdict + halted * (verdict != "NO-GO")
        line = f"{head}{said}. {'; '.join(wrong)}. Ready: {fine}."
    else:
        line = f"{head}READY{halted}. {'; '.join(ready)}."
    line = " ".join(line.splitlines())  #: an error's own line breaks never split the row
    with (root / PREFLIGHTS).open("a", encoding="utf-8") as kept:
        kept.write(f"{line}\n")
    _keep_verdict(root, now, ready, wrong)
    return not wrong, line


def _keep_verdict(root: Path, now: datetime, ready: list[str], wrong: list[str]) -> None:
    """Keep the verdict whole beside its line: each check's name, ready or not, and full reason."""
    checks = [
        {"name": name, "ready": good, "reason": reason.strip()}
        for good, said in [(True, r) for r in ready] + [(False, w) for w in wrong]
        for name, sep, reason in [said.partition(": ")]
        if sep
    ]
    kept = {"day": f"{now.date():%Y-%m-%d}", "at": now.isoformat(), "ready": not wrong}
    whole = json.dumps({**kept, "checks": checks})  #: built first: a failure leaves the old file
    (root / "preflight.json").write_text(whole, encoding="utf-8")


def _moments(on: date) -> list[datetime]:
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
    """A step at each moment: the failed ones named, why the run stopped if a market came near or
    its own time (RUN_SECONDS) was spent, and the steps not run."""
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
    named = [*failed, *filter(None, [stopped])]
    steps = f"; steps that failed: {', '.join(named)}" * bool(named)
    passed = f" ({total - unrun - len(failed)} of {total} steps passed"
    return f"{steps}{passed}{f', {unrun} not run' * bool(unrun)})"


def _ending(
    desk: Desk, on: date, now: datetime, found: Found, before: paper.Account, door: placing.Shut
) -> list[str]:
    cancels = placing.Paper(
        listing.read(TRADED, door), desk.root, lambda: now, door
    ).cancel_answer()
    wrong = _amiss(desk, on, cancels.ended, _changes(found, before, door))
    if cancels.refused:
        wrong.append(f"cancel refused for {list(cancels.refused)} ({cancels.why})")
    return wrong


@one_pass()  # a whole day's steps read the store thousands of times (RB-752)
def rehearse(
    root: Path, now: datetime, clock: Callable[[], datetime] = lambda: datetime.now(UTC)
) -> tuple[bool, str]:
    """THE REHEARSAL (the module's words) on a new record under root: whether it is GO, and its one
    line. Never while a market trades, is about to or just did (desk.trading_hours)."""
    today = now.date()
    try:
        before = paper.whole(paper.Door(paper.DESK))
        old = frozenset(e.execution_id for e in reports.read(paper.Door(paper.DESK)))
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
    on = _last(today)
    said: list[str] = []

    def post(text: str) -> int:
        said.append(text)
        return len(said)

    moments = _moments(on)
    found = Found(
        frozenset(h.name for h in before.holdings if h.shares),
        frozenset(o.broker_id for o in before.orders),
    )
    #: the account found, its fills too, is not the rehearsal's to see
    door = placing.Shut(paper.DESK, found, old=old)
    desk = _desk(root / REHEARSALS / f"{now:%Y%m%dT%H%M%S}", post, root.parent)
    #: the desk's switch, rehearsed; its pretend moments ask the broker for no bar
    desk = replace(desk, door=door, fresh=None, clock=None, zoo=(root / ZOO_ON).exists())
    desk = replace(desk, rules=soaking(root, desk.rules))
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
        told += pnl.spans_told(desk.hot, list(daily), now)
        told += tape.told(desk.root.parent / tape.RUNS_HOME, now)  #: its streak (his 3 Dec)
        return told + bar_rounds.zoo_hour(desk.root, now)  #: the zoo's hour, in this message alone

    messenger.hourly(desk.root, now, words, desk.post)
    running_say.note_waiting(desk.root, now, "the hour's profit was not taken")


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
