"""simcitycmd - SIMCITY'S COMMAND LINE, as the runner asks for it (`python -m desk.simcity`).

    python -m desk.simcity          a night of the first TWENTY worlds
    python -m desk.simcity --full   a night of all the hundred (the weekends')
    python -m desk.simcity --more   the NEXT unused thousand fresh seeds, logged before they start
        in KESTREL2_DATA/simcity/seeds.jsonl; each that breaks a promise is kept in failing.jsonl

It lives the saved lines of the desk's price store (the keeper's door), in the folder the
environment names (KESTREL2_DATA), with the desk's own capital and the pound's rate of the day, and
adds the night's one record to the desk's folder, red or green. Its answer is the night in words,
and the code is 0 for a green night, 1 for a red one. A deep run appends its words as one line to
the deep record the pre-flight reads (`DEEP_RECORD`), `RED: ` first when it is red.
A --full night first rehearses the restart, lost broker link and go-flat drills (desk.drills):
a broken one is named in its words and makes it red.

THE DEEP RUN (--full) ends in named lines more, none left out (`DEEP`). STRESS: the saved
history lived once in its true order through the money path, and the yardstick's worst days told,
each with the book the broker's and no order left working. CALIBRATION: the rungs' pass rate on the
night's noise worlds, which is lab/ work the desk may not import: the line says it was not run.
LIFECYCLE: every order the stress replay sent, counted by where it ended; a stuck one is red.
ROUND TRIP: each order type sent once on a fresh pretend broker; one ending otherwise is red.
BREAKS: on a weekend each gap-night promise and the book's agreement is broken in turn in world 0,
and the line says how many were caught. A red run ends on `Red because:`, naming every cause."""

from __future__ import annotations

import json
import logging
import os
import sys
import threading
import traceback
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from functools import partial
from itertools import pairwise
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TypeVar

from desk import command, day, drills, keeper, orders, simcity, supervisor
from desk.broker import Pretend
from desk.lines import TRADED, YARDSTICK, Line
from desk.orders import Order, Sale, Settings
from desk.simcity_checks import HALTS, RECORDED, SELLS_AT_OPEN, Archive
from desk.store import Bar

USAGE = "python -m desk.simcity [--full | --more]"
FAILING = Path("simcity") / "failing.jsonl"  #: under KESTREL2_DATA: one line per failing seed
SOAKED = Path("simcity") / "seeds.jsonl"  #: under KESTREL2_DATA: one line per block lived
FIRST, BLOCK = 100, 1000  #: the first fresh seed (0-99 are the nights'), and a block
QUICK = range(20)  #: the weekdays' night: a fifth of the worlds
LIMIT = 7200.0  #: seconds the store read and the stress replay may take; a hang took six hours
PER_WORLD = 360.0  #: seconds each world may take: the 20 worlds of a night keep their 7200
T = TypeVar("T")
WORST = 5  #: the yardstick's worst days the stress pass tells
NO_CALIBRATION = (
    "Calibration: NOT RUN - the rungs' pass rate on noise worlds is lab/ work and the desk "
    "may not import lab/; the rungs lane owes it."
)
BROKEN_ON_PURPOSE = (SELLS_AT_OPEN, RECORDED, HALTS, simcity.NO_FAULT)  #: a weekend plants each
#: the three buy limits the night's promises judge (simcity._cost_and_limits), named in words
PROMISES_JUDGE = frozenset({"loss limits", "room", "open risk"})
UNJUDGED_HEAD = "Limits of the buy gate no promise of this night judges: "


def unjudged() -> str:
    """THE LIMITS LEFT UNJUDGED: each word of the buy gate's list (orders.BUY_LIMITS) that no
    promise judges, once each, in the list's order, read when it prints."""
    said = dict.fromkeys(words for each in orders.BUY_LIMITS.values() for words in each)
    return UNJUDGED_HEAD + ", ".join(words for words in said if words not in PROMISES_JUDGE) + "."


OFF_DAY = "Breaks: not due - the deliberate breaks run on a weekend."
DEEP = ("Stress:", "Calibration:", "Round trip:", "Breaks:")  #: each is on every deep line
DEEP_RECORD = dict(command.JOB_RECORDS)["the last deep run"]  #: read by the pre-flight


@dataclass(frozen=True)
class Lifecycle:
    """THE LIFECYCLE CENSUS: the orders a broker received, each counted once by where it ended."""

    filled: int
    part: int  #: filled in part, the reason given
    refused: int  #: none filled, and not working
    stuck: int  #: left working at the broker, unfilled

    def words(self) -> str:
        """The census as the deep run's last line."""
        total = self.filled + self.part + self.refused + self.stuck
        return (
            f"Lifecycle: {total} orders, {self.filled} filled, {self.part} part-filled, "
            f"{self.refused} refused, {self.stuck} stuck working."
        )


def lifecycle(pretend: Pretend) -> Lifecycle:
    """Every order id the broker received, by the end its own report tells."""
    stuck, ends = set(pretend.working()), {"filled": 0, "part": 0, "refused": 0, "stuck": 0}
    for order_id in dict.fromkeys(pretend.submitted()):
        report = pretend.report(order_id)
        if order_id in stuck:
            ends["stuck"] += 1
        elif report is None or not report.fills:
            ends["refused"] += 1
        else:
            ends["filled" if report.reason is None else "part"] += 1
    return Lifecycle(**ends)


def stress(
    archive: Mapping[Line, Sequence[Bar]],
    room: Settings,
    rates: Mapping[str, Decimal],
    tell: Callable[[str], object] = str,
) -> tuple[str, Lifecycle]:
    """THE STRESS PASS: the saved lines lived once in their true order at the pretend broker; on the
    yardstick's WORST days the book must be the broker's, no order left working: each is named."""
    steady = archive[YARDSTICK]
    falls = sorted(pairwise(steady), key=lambda pair: pair[1].close / pair[0].close)[:WORST]
    worst, broke = {bar.day for _, bar in falls}, list[str]()
    pretend, began = Pretend(archive, {}), steady[0].day
    sessions = sorted({b.day for bars in archive.values() for b in bars if b.day > began})
    with TemporaryDirectory() as scratch:
        for on in sessions:
            pretend.open(on)
            saved = {
                x: [b for b in bars if b.day <= on]
                for x, bars in archive.items()
                if bars[0].day < on
            }
            try:
                record = day.run(Path(scratch), saved, pretend, room, on, rates)
            except ValueError as refusal:  #: the desk's own word that it cannot go on: told
                broke.append(f"{on}: the desk refused, saying: {refusal}")
                tell(broke[-1])
                break
            if on in worst and (record.mismatches or pretend.working()):
                broke.append(f"{on}: the book was not the broker's or an order was left working")
                tell(broke[-1])
    told = ", ".join(sorted(d.isoformat() for d in worst))
    verdict = f"BROKEN: {'; '.join(broke)}" if broke else "all kept"
    words = f"Stress: the {len(worst)} worst days ({told}) replayed in order: {verdict}."
    return words, lifecycle(pretend)


def round_trip(archive: Mapping[Line, Sequence[Bar]], tell: Callable[[str], object] = str) -> str:
    """THE ROUND TRIP: on the yardstick's last session, a fresh pretend broker is sent each order
    type in turn, judged by where its holding and stop then stand; one amiss is BROKEN."""
    line, bar = YARDSTICK, archive[YARDSTICK][-1]
    symbol, low, moved, pretend = line.symbol, bar.low / 2, bar.low * 3 / 4, Pretend(archive, {})
    pretend.open(bar.day)

    def buy(order_id: str, cancel: bool = False) -> None:
        pretend.place(Order(order_id, line, 2, bar.open, Decimal(1), low))
        if cancel:  #: its stop taken off again
            pretend.cancel_stop(symbol)

    def stands(held: int, stop: tuple[int, Decimal] | None) -> Callable[[], bool]:
        return lambda: (
            dict(pretend.holdings()).get(symbol, 0) == held
            and pretend.resting_stops().get(symbol) == stop
        )

    steps: tuple[tuple[str, Callable[[], object], Callable[[], bool]], ...] = (
        ("a buy", lambda: buy("TRIP-buy"), lambda: pretend.fills()[-1].quantity == 2),
        ("a rested stop", lambda: None, stands(2, (2, low))),
        ("a moved stop", lambda: pretend.restop(symbol, moved), stands(2, (2, moved))),
        ("a sale", lambda: pretend.place(Sale("TRIP-sale", line, 1)), stands(1, (1, moved))),
        ("a triggered stop", lambda: pretend.restop(symbol, bar.high), stands(0, None)),
        ("a cancel", lambda: buy("TRIP-again", cancel=True), stands(2, None)),
    )
    otherwise = []
    for name, send, ended in steps:
        send()
        if not ended():
            otherwise.append(name)
            tell(f"round trip: {name} ended otherwise")
    told = f"Round trip: {len(steps)} order types through a fresh pretend broker on {symbol}"
    if otherwise:
        return f"{told}, {bar.day}: BROKEN: {', '.join(otherwise)} ended otherwise."
    return f"{told}, {bar.day}: each ended as sent."


def breaks_told(
    archive: Mapping[Line, Sequence[Bar]],
    room: Settings,
    rates: Mapping[str, Decimal],
    now: datetime,
    tell: Callable[[str], object] = str,
) -> str:
    """THE WEEKEND'S BREAKS: world 0 lived once more on a scratch folder for each promise of
    BROKEN_ON_PURPOSE, that promise planted wrong; each must turn red, else it judges nothing."""
    missed = []
    for promise in BROKEN_ON_PURPOSE:
        with TemporaryDirectory() as scratch:
            night = simcity.run(Path(scratch), archive, room, rates, now, range(1), planted=promise)
        if not any(promise in broken for broken in night.broken):
            missed.append(promise)
            tell(f"breaks: turned nothing red: {promise}")
    count = len(BROKEN_ON_PURPOSE)
    told = f"Breaks: {count} planted ({'; '.join(BROKEN_ON_PURPOSE)}), {count - len(missed)} caught"
    return f"{told}: BROKEN: turned nothing red: {'; '.join(missed)}." if missed else f"{told}."


def soak(data: Path, now: datetime) -> range:
    """THE NEXT BLOCK: the seeds after the highest logged, logged before they are lived."""
    path, start = data / SOAKED, FIRST
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            block = json.loads(line)
            start = max(start, block["first"] + block["count"])
    path.parent.mkdir(parents=True, exist_ok=True)
    entry = {"first": start, "count": BLOCK, "date": now.date().isoformat()}
    with path.open("a", encoding="utf-8") as kept:
        kept.write(json.dumps(entry) + "\n")
    return range(start, start + BLOCK)


def more(
    data: Path,
    saved: Mapping[Line, Sequence[Bar]],
    room: Settings,
    rates: Mapping[str, Decimal],
    now: datetime,
) -> tuple[range, int]:
    """MORE WORLDS: the next fresh block, each seed lived alone on a scratch folder, so no night
    kept nor the deep record is touched; one that breaks a promise is appended, with the commit, to
    FAILING. A promise about the whole block (a scenario never drawn) is no seed's: not kept."""
    asked = supervisor.git(("git", "rev-parse", "HEAD"))
    head = asked.stdout.strip()
    if asked.returncode or len(head) != 40:
        raise ValueError(f"SimCity more: the commit cannot be read (git said {asked.stderr!r})")
    seeds, failed = soak(data, now), 0
    for seed in seeds:
        try:
            with TemporaryDirectory() as scratch:
                night = within(
                    PER_WORLD,
                    f"seed {seed}",
                    partial(simcity.run, Path(scratch), saved, room, rates, now, [seed]),
                )
            broke = [b for b in night.broken if not b.startswith(("never happened:", "every rule"))]
        except Exception as died:
            logging.exception("SimCity's seed %s died", seed)
            broke = [f"died: {type(died).__name__}: {' '.join(str(died).split())[:300]}"]
        if broke:
            failed += 1
            entry = {"seed": seed, "promises": broke, "commit": head}
            with (data / FAILING).open("a", encoding="utf-8") as kept:
                kept.write(json.dumps(entry) + "\n")
    return seeds, failed


FULL_BLOCK = 40  #: worlds a deep night lives, so it ends well inside its six hours


def full_block(now: datetime) -> range:
    """THE DEEP NIGHT'S BLOCK of at most FULL_BLOCK worlds, by the date: each in turn, for ever."""
    worlds = simcity.WORLDS
    blocks = -(-len(worlds) // FULL_BLOCK)
    start = now.toordinal() % blocks * FULL_BLOCK
    return worlds[start : start + FULL_BLOCK]


def every_stack() -> str:
    """THE DUMP: every live thread by name, its whole stack, the outermost frame first."""
    names = {each.ident: each.name for each in threading.enumerate()}
    return "\n".join(
        f"--- {names.get(ident, '?')} ({ident}) ---\n"
        + "".join(traceback.format_stack(frame)).strip()
        for ident, frame in sys._current_frames().items()
    )


def within(limit: float, phase: str, work: Callable[[], T]) -> T:
    """THE FAST FAIL: work run in a thread; not ended in limit seconds, an error says where."""
    done: list[T] = []
    failed: list[BaseException] = []

    def target() -> None:
        try:
            done.append(work())
        except BaseException as died:  # noqa: BLE001 - handed to the caller, raised there
            failed.append(died)

    thread = threading.Thread(target=target, daemon=True)
    thread.start()
    thread.join(limit)
    if thread.is_alive():
        raise TimeoutError(
            f"SimCity stuck in {phase}: no end in {limit:g} s; every thread's stack, "
            f"outermost call first, the work's own thread {thread.ident}:\n{every_stack()}"
        )
    if failed:
        raise failed[0]
    return done[0]


def main(
    argv: Sequence[str] = sys.argv[1:],
    env: Mapping[str, str] = os.environ,
    clock: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> int:
    """THE COMMAND LINE (USAGE): the night's words printed, and 0 only if it is green. A deep run
    keeps one line on the deep record, red and naming the error if it dies."""
    if argv not in ([], ["--full"], ["--more"]):
        raise SystemExit(USAGE)
    root, now = Path(env["KESTREL2_DATA"]) / command.ROOT, clock()
    if not root.is_absolute():
        raise SystemExit(f"KESTREL2_DATA names no whole path to a folder: {root.parent}")
    if argv == ["--more"]:
        return _more(root.parent, now)
    found = list[str]()  #: what the night finds broken, as it finds it: kept though it dies
    broken = list[str]()  #: the drills' broken promises, apart from what the worlds find
    try:
        broken += _drilled(argv, root, now)  #: before the worlds, so they cannot take them too
        red, said = _lived(argv, root, now, found)
    except Exception as died:
        late = isinstance(died, OutOfTime)
        if argv:
            why = f"SIMCITY DIED{' RED' * bool(found or broken)}, {now:%Y-%m-%d %H:%M} UTC: "
            why += "".join(f"{words} " for words in broken)
            why += f"BROKEN BEFORE IT DIED: {'; '.join(found)}. " * bool(found)
            why += f"{'TimeoutError' if late else type(died).__name__}: {died}"
            _keep(root, red=True, said=why)
        if late:
            sys.stdout.write(f"{died}\n")
            return 1
        raise
    if argv:
        _keep(root, red=red or bool(broken), said=" ".join((*broken, said)))
    return int(red or bool(broken))


def _drilled(argv: Sequence[str], root: Path, now: datetime) -> list[str]:
    """A full night's drills (desk.drills), each broken one printed as it is found."""
    broken = drills.rehearse(root, now) if argv == ["--full"] else []
    sys.stdout.write("".join(f"{words}\n" for words in broken))
    return broken


class OutOfTime(TimeoutError):
    """The worlds outlasted the night's limit: no verdict, and how many of them finished."""


def _read(data: Path, now: datetime) -> tuple[Archive, Settings, Mapping[str, Decimal]]:
    """What every run lives on: the saved prices, the desk's capital and the day's rates."""
    held = partial(keeper.saved, data, now.date(), TRADED)
    saved, _parked = within(LIMIT, "reading the price store", held)
    return saved, Settings(command.CAPITAL), command.rates(data, now.date())


def _more(data: Path, now: datetime) -> int:
    """The `--more` run: its words to stdout, code 1 if any seed broke a promise; no deep line."""
    seeds, failed = more(data, *_read(data, now), now)
    sys.stdout.write(
        f"SimCity more: seeds {seeds[0]}-{seeds[-1]}, {failed} failing, kept in {FAILING}.\n"
    )
    return int(failed > 0)


def _keep(root: Path, *, red: bool, said: str) -> None:
    """The deep run's one line on the deep record: every break in its words a space."""
    root.mkdir(parents=True, exist_ok=True)  #: a night dead before the folder is made says so
    with (root / DEEP_RECORD).open("a", encoding="utf-8") as kept:
        kept.write(f"{'RED: ' if red else ''}{' '.join(said.split())}\n")


def _lived(argv: Sequence[str], root: Path, now: datetime, found: list[str]) -> tuple[bool, str]:
    """The night lived and printed: whether it is red, and all its words; `found` as it goes."""
    saved, room, rates = _read(root.parent, now)
    full = argv == ["--full"]
    worlds, cores = (full_block(now), os.cpu_count() or 1) if full else (QUICK, 1)
    lives = list[simcity.Account]()
    try:
        night = within(
            PER_WORLD * len(worlds),
            "the worlds",
            lambda: simcity.run(root, saved, room, rates, now, worlds, "", cores, lives),
        )
    except Exception as died:
        found[:] = ["its finished worlds were not read"]  #: stands only if the next line dies
        found[:] = simcity.breaks(root, list(lives), worlds, saved)
        if isinstance(died, TimeoutError):
            told = f"NO VERDICT: {len(lives)} of {len(worlds)} worlds finished in the time limit."
            raise OutOfTime(told) from died
        raise
    block = f" Full: seeds {worlds[0]}-{worlds[-1]} of {len(simcity.WORLDS)}." if full else ""
    print(night.words() + block)  # noqa: T201 - the command's answer to whoever asked
    if argv == []:
        return not night.green, night.words()
    causes = [f"no scenario for {part}" for part in night.bare]
    causes += [*night.broken, *night.alarms]
    tell, found[:] = found.append, causes
    deep, census = within(LIMIT, "the stress replay", lambda: stress(saved, room, rates, tell))
    found += [deep] * ("BROKEN" in deep)
    found += [f"{census.stuck} orders stuck working"] * bool(census.stuck)
    breaks = breaks_told(saved, room, rates, now, tell) if now.weekday() >= 5 else OFF_DAY
    trip = round_trip(saved, tell)
    causes += [line for line in (deep, trip, breaks) if "BROKEN" in line]
    causes += [f"{census.stuck} orders stuck working"] if census.stuck else []
    lines: tuple[str, ...] = (deep, NO_CALIBRATION, trip, breaks, census.words(), unjudged())
    if causes:  #: the last line of a red run
        lines += (f"Red because: {' '.join('; '.join(causes).split())}.",)
    print(*lines, sep="\n")  # noqa: T201 - the deep run's last lines
    return bool(causes), " ".join((night.words() + block, *lines))
