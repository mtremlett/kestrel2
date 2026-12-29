"""conformance_tape - what the conformance run needs to know of the desk beside it: a desk
round's hours (no run begins within LEAD minutes of one), the desk's own share of the account read
before a run, and the soak: one
conformance round, its line kept in the soak ledger (`soak.csv`, R-RUNNER-223), whatever ended it.
THE GOAL AS A NUMBER (his Thu 3 Dec, "a consistent run of green trades"): each market's runs done
clean in a row, read from that ledger by one function (streaks), told in his hourly (told)."""

from __future__ import annotations

import csv
import hashlib
import re
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from datetime import time as hour
from decimal import Decimal
from itertools import islice
from pathlib import Path

from desk import order_times, paper, venues
from desk.broker import Fill

RUNS_HOME = "conformance"  #: its records' folder, beside the desk's (command.ROOT)
MARKETS = {"london": "LSE", "us": "US"}  #: the command's word for each venue
MARKET_NAMES = {"london": "UK", "us": "US"}  #: each market, as his message names it
NOTHING, BARRED = "CONFORMANCE {}: nothing done, {}.", "CONFORMANCE {} NOT BEGUN, nothing sent: "
NOT_MADE = " FAULT: no run was made."  #: ends a NOTHING line for a run it could not make
RUN_STOPPED = "CONFORMANCE {} FAULT, the run stopped: "  #: a run ended by an error: its ledger row
#: a run with a step not tried: its unfilled buys and the steps not tried, each by name
PART = " PART, not every step was tried: unfilled buys: {}; steps not tried: {}."
FAULT_MARKS = (" Its fault: ", "nothing sent: ", "FIRST-LIGHT FAULT: ", "the run stopped: ")
EVERY = timedelta(minutes=15)  #: the runner's round of each soak (its daily.py: every=900)
LEAD = 10  #: minutes before a desk round's start from which no run begins
RUNS_A_DAY = 3  #: runs of one market begun in a day, no more (his 18 Dec)
SESSION_THIRDS = ("opening", "middle", "close")  #: the thirds of a session an order test proves
PROVEN_FOR = timedelta(days=7)  #: how long a clean run proves its third
CODE_TRIES = 2  #: of one order code in a day: the roll call, and one more if it was not clean
#: THE ROLL CALL's hour (UK, his 22 Dec): from when a market's one run a day may begin. Before the
#: desk's first round there is no room: New York's begins as it opens, and before 09:00 4 of 20
#: of London's test buys filled, 334 of 341 after. So it is next after it (December's: 09:01-09:11).
ROLL_CALL = {"london": hour(9, 30), "us": hour(15, 0)}
#: THE ROTA (RB-1115, 28 Dec): a session's turn is its open (ROLL_CALL), middle or close hour (UK),
#: in that order from ROTA_FROM, counted in the market's own sessions; never by chance.
ROTA = {"london": (hour(12), hour(14)), "us": (hour(17, 30), hour(19, 30))}
ROTA_FROM = date(2026, 12, 29)
#: The files an order goes through: a change to one is owed a run of its own.
ORDER_FILES = "book* broker clearance conformance* gateway kill order* paper placing* restop"
ORDER_CODE = hashlib.sha256(  #: a hash of them as this run loaded them, kept in its end mark
    b"\0".join(
        f.read_bytes().replace(b"\r\n", b"\n")  # bounded: a source file, capped by a guard
        for name in ORDER_FILES.split()
        for f in sorted(Path(__file__).parent.glob(f"{name}.py"))
    )
).hexdigest()
#: A desk round's hours (UK), when the read of the day's cancelled orders is not made.
ROUNDS = ((hour(8, 0), hour(8, 30)), (hour(14, 30), hour(15, 0)))
#: When each venue's round of orders may begin (UK): no London market order sent before 09:00 has
#: filled, 31 of 31 after it did (R-RUNNER-453), so London's waits out the dead window.
STARTS = {"LSE": hour(9, 0), "US": hour(14, 30)}


UNFILLED_LIMIT = "a limit that cannot fill, cancelled and seen gone"  #: a run's step, slot 4
RESTORED = "a stop gone missing, put back by the desk's own recovery"  #: a run's step
SET_ASIDE = "failed-"  #: a run's tape name until it ends clean
RUN_LONGEST = timedelta(minutes=30)  #: a tape with no end mark, older than this, is no run going


def tape_end(record: Path) -> Path:
    """The mark a run leaves beside its tape when it ends, however it ends, the order code it ran
    in it: no reader ever holds the tape a run is replacing (Windows, pattern 19)."""
    return record.with_name(
        record.name.replace("trades-", "ended-", 1).replace(SET_ASIDE, "ended-", 1)
    )


def keep(record: Path, clean: bool) -> Path:
    """A run's tape earns the name the pre-flight reads (`trades-`) only when the run ended clean.
    Until then, and so after a run killed part-way, it is set aside (`failed-`): it still counts
    among the day's tries (made), never as the order test done. Its name after."""
    if not (clean and record.exists()):
        return record
    named = record.with_name(record.name.replace(SET_ASIDE, "trades-", 1))
    named.write_bytes(record.read_bytes())  # bounded: one run's dozen rows
    record.unlink()
    return named


def tapes(root: Path) -> list[Path]:
    """Every run's tape, the set aside with the clean, so a run going or died is seen."""
    return [t for kind in ("trades-", SET_ASIDE) for t in root.glob(f"{kind}*-*-*.csv")]


def running(root: Path, now: datetime) -> str | None:
    """The market of the conformance run going now: its newest tape (<name>-<market>-<day>-<hhmm>
    .csv, stamped in UTC) was begun within RUN_LONGEST and has no end mark; else None."""
    newest = sorted(tapes(root), key=lambda p: p.stem.split("-", 2)[2])
    if not newest or tape_end(newest[-1]).exists():
        return None
    _, market, day, at = newest[-1].stem.split("-")
    began = datetime.strptime(day + at, "%Y%m%d%H%M").replace(tzinfo=UTC)
    return market if timedelta(0) <= now - began <= RUN_LONGEST else None


def made(root: Path, market: str, now: datetime) -> tuple[str, bool]:
    """Why the market is owed no more runs today (empty: one is owed), and whether a clean one is
    why. ONE clean run of the order code as it is now; a second try when the first was not clean;
    a change to the order code is owed its own, RUNS_A_DAY in all."""
    ran = [
        t.name
        for kind in ("trades-", SET_ASIDE)
        for t in root.glob(f"{kind}{market}-{now:%Y%m%d}-*.csv")
    ]
    ends = {name: tape_end(root / name) for name in ran}
    #: a run that died left no mark: it is counted a try of the code as it is
    code = dict.fromkeys(ran, "")
    code |= {
        name: end.read_text()  # bounded: one hash
        for name, end in ends.items()
        if end.exists()
    }
    ours = [name for name in ran if code[name] in ("", ORDER_CODE)]
    if any(_clean(said) and name in said for _, _, said in _rows(root) for name in ours):
        return "today's run is made, clean", True
    spent = len(ours) >= CODE_TRIES or len(ran) >= RUNS_A_DAY
    return f"{len(ran)} runs are made today, none clean of the order code as it is" * spent, False


def turn(market: str, session: venues.Hours) -> datetime:
    """From when the market's run of this session may begin. A turn too late for a round to fall
    between it and the last moment a run may begin before the close gives way to the open's."""
    day = venues.uk_time(session.open)
    held = venues.sessions(MARKETS[market], ROTA_FROM, day.date())
    hours = (ROLL_CALL[market], *ROTA[market])
    at = datetime.combine(day.date(), hours[max(len(held) - 1, 0) % len(hours)], day.tzinfo)
    if at + RUN_LONGEST + EVERY > session.close:
        at = datetime.combine(day.date(), ROLL_CALL[market], day.tzinfo)
    return at


def round_at(now: datetime, lead: int) -> bool:
    """Whether a desk round runs at the moment, or begins within lead minutes."""
    at = venues.uk_time(now).time()
    ahead = (datetime.combine(date.min, at) + timedelta(minutes=lead)).time()
    return any(start <= ahead < end or start <= at < end for start, end in ROUNDS)


def share(
    raw: paper.Account, mine: Mapping[str, int]
) -> tuple[dict[str, Decimal], set[str], tuple[str, ...]]:
    """The desk's share of the account, read whole before the run: what it holds, by the
    broker's name for each, and the lines (contracts) its side (the desk's and the zoo's) has
    an order on.
    mine is the run's own book by the broker's name (an earlier run's holding is its own, not the
    desk's, so it is no part of the share); a name both hold, in different shares, is named."""
    held = {h.name: h.shares for h in raw.holdings if h.shares and h.name not in mine}
    overlap = tuple(
        f"{h.name}: the broker holds {h.shares}, this run's own book {mine[h.name]}; the desk's "
        "share and the run's own meet on one line"
        for h in raw.holdings
        if h.name in mine and h.shares != mine[h.name]
    )
    return held, {o.contract for o in raw.orders if o.client in paper.SIDE}, overlap


def own_shares(fills: Iterable[Fill], *ids: str) -> Decimal:
    """THE RUN'S OWN SHARES of a line: what its own orders (ids) bought less what they sold, from
    its fills alone, never the account's remainder, which a neighbour's trades move."""
    return Decimal(sum(f.quantity for f in fills if f.order_id in ids))


Round = Callable[[Path, str, Callable[[], datetime]], tuple[bool, str]]  #: conformance.trade
LEDGER, HEAD = "soak.csv", ("at", "market", "answer")


def soak(root: Path, market: str, clock: Callable[[], datetime], trade: Round) -> tuple[bool, str]:
    """One round, and its line in the ledger: whether all is well, and the round's one line."""
    now = clock()
    try:
        good, line = trade(root, market, clock)
    except Exception as error:  #: never silence: the row says it, and the error stands
        _kept(root, now, market, f"{RUN_STOPPED.format(market)}{type(error).__name__}: {error}")
        raise
    _kept(root, now, market, line)
    return good, line


def _kept(root: Path, now: datetime, market: str, line: str) -> None:
    """A round's line, added to the soak ledger."""
    path = root / LEDGER
    fresh = not path.exists()
    root.mkdir(parents=True, exist_ok=True)
    with path.open("a", newline="", encoding="utf-8") as kept:
        out = csv.writer(kept)
        if fresh:
            out.writerow(HEAD)
        out.writerow((now.isoformat(), market, line))


@dataclass(frozen=True)
class Streak:
    """A market's runs as the ledger has them, newest back."""

    clean: int  #: runs done with no fault, in a row: the goal's number
    begun: datetime | None  #: the newest run begun (its steps tried), clean or not
    fault: tuple[datetime, str] | None  #: the newest fault: when, its line and its own words
    alike: int = 0  #: the newest faults in a row for one reason (`_reason`); a run between ends it


def _fault(said: str) -> str:
    """A fault's own words: what follows its last marker (FAULT_MARKS), else the whole line."""
    cut = max(FAULT_MARKS, key=said.rfind)
    return said[said.rfind(cut) + len(cut) :].removesuffix(".") if cut in said else said


def _reason(words: str) -> str:
    """A fault's reason: its words before any bracketed detail (an order id differs run to run)."""
    return words.split(" (", 1)[0]


def streaks(root: Path) -> dict[str, Streak]:
    """THE ONE FUNCTION: each market's clean runs in a row, its newest run begun and its newest
    fault, from the soak ledger. A round that did nothing for a ruled reason (NOTHING) is
    neither; every other row
    that is not a run done clean is a fault, and the count starts again."""
    kept = {m: Streak(0, None, None) for m in MARKETS}
    for at, market, said in _rows(root):
        kept[market] = _after(kept[market], market, datetime.fromisoformat(at), said)
    return kept


def _rows(root: Path) -> Iterator[list[str]]:
    """The soak ledger's rows (at, market, answer), a line at a time, as it grows."""
    if (path := root / LEDGER).exists():
        with path.open(newline="", encoding="utf-8") as ledger:
            yield from islice(csv.reader(ledger), 1, None)


def _clean(said: str) -> bool:
    """Whether a ledger line is a run that tried every step and finished with no fault."""
    return (
        " steps done on " in said
        and " PART, " not in said
        and not any(word in said for word in ("FAILED", "FAULT"))
    )


def last_clean(root: Path) -> datetime | None:
    """THE ONE ANSWER: the moment of the newest run, in either market, that finished every step
    clean, or None. A failed, part, barred, empty or stopped round is never one."""
    clean = [at for at, _market, said in _rows(root) if _clean(said)]
    return datetime.fromisoformat(clean[-1]) if clean else None


def _after(was: Streak, market: str, when: datetime, said: str) -> Streak:
    """A market's streak after one more round of the ledger."""
    if said.startswith(NOTHING.format(market, "")[:-3]) and NOT_MADE not in said:
        return was
    done = " steps done on " in said
    if done and " PART, " in said and not any(word in said for word in ("FAILED", "FAULT")):
        return Streak(was.clean, when, was.fault)  #: part tried: neither a clean run nor a fault
    if done and not any(word in said for word in ("FAILED", "FAULT")):
        return Streak(was.clean + 1, when, was.fault)
    on = re.search(r" steps done on (\S+?),", said)  #: the line it traded, if it began
    who = on[1] if on else MARKET_NAMES[market]
    words = f"{who}: {_fault(said)}"
    same = was.alike and was.fault and _reason(was.fault[1]) == _reason(words)
    return Streak(0, when if done else was.begun, (when, words), was.alike + 1 if same else 1)


def _stalled(market: str, begun: datetime | None, now: datetime) -> timedelta | None:
    """How long the market's roll call has been owed today with no run begun, from its turn, when
    that is two rounds (EVERY) or more; else None. A day whose run was begun is owed no other."""
    hours = venues.open_at(MARKETS[market], now)
    if hours is None or now >= hours.close or round_at(now, LEAD):
        return None
    uk = venues.uk_time(now)
    if begun and venues.uk_time(begun).date() == uk.date():
        return None
    since = max(turn(market, hours), hours.open)
    return now - since if now - since >= 2 * EVERY else None


def lines_proven(root: Path, now: datetime) -> set[str]:
    """The lines a clean run traded within PROVEN_FOR, by the symbol its ledger line names."""
    named = (
        re.search(r" steps done on (\S+?),", said)
        for at, _market, said in _rows(root)
        if _clean(said) and now - datetime.fromisoformat(at) < PROVEN_FOR
    )
    return {on[1] for on in named if on}


def unproven(root: Path, now: datetime) -> list[tuple[str, str]]:
    """Each market's thirds of its session no clean run was begun in within PROVEN_FOR."""
    done = _reached(root, lambda when: now - when < PROVEN_FOR)
    return [part for part in _parts() if part not in done]


def proven_today(root: Path, now: datetime) -> list[tuple[str, str]]:
    """Each market's thirds of its session a clean run begun on now's UK day was begun in."""
    today = venues.uk_time(now).date()
    done = _reached(root, lambda when: venues.uk_time(when).date() == today)
    return [part for part in _parts() if part in done]


def _parts() -> list[tuple[str, str]]:
    return [(market, part) for market in MARKETS for part in SESSION_THIRDS]


def _reached(root: Path, counts: Callable[[datetime], bool]) -> set[tuple[str, str]]:
    """The thirds a clean run was begun in, of the runs whose moment counts."""
    reached = set[tuple[str, str]]()
    for at, market, said in _rows(root):
        when = datetime.fromisoformat(at)
        if not (_clean(said) and counts(when)):
            continue
        if hours := venues.open_at(MARKETS[market], when):
            third = len(SESSION_THIRDS) * (when - hours.open) // (hours.close - hours.open)
            last = len(SESSION_THIRDS) - 1  #: the auction is the close's
            reached.add((market, SESSION_THIRDS[min(third, last)]))
    return reached


def told(root: Path, now: datetime) -> str:
    """His hourly line: each market's clean runs in a row and the last fault, in its own words;
    and a market whose roll call is two rounds late, said as a FAULT, never silence; and each of
    today's orders that ended unfilled with none of the broker's words kept (wordless); and the
    parts of each session not proven this week."""
    kept = streaks(root)
    said = "\nConformance: " + ", ".join(f"{MARKET_NAMES[m]} {s.clean}" for m, s in kept.items())
    said += " clean in a row"
    faults = [(s.fault, s.alike) for s in kept.values() if s.fault]
    if faults:
        (at, words), alike = max(faults)
        when = venues.uk_time(at)
        day = "" if when.date() == venues.uk_time(now).date() else f"{when:%a %d %b} "
        said += f"; last fault {day}{when:%H:%M} UK, {words}"
        said += f"; {alike} in a row for the same reason" * (alike > 1)
    if parts := [f"{MARKET_NAMES[m]} {part}" for m, part in unproven(root, now)]:
        said += f"\nNot proven in 7 days: {', '.join(parts)}."
    for market, s in kept.items():
        if late := _stalled(market, s.begun, now):
            name, minutes = MARKET_NAMES[market], int(late.total_seconds() // 60)
            if why := made(root, market, now)[0]:
                said += f"\n{name}: {why}"
            else:
                said += f"\n🚨 Conformance FAULT: no {name} run begun for {minutes} minutes"
                said += " while its market is open"
    midnight = datetime.combine((uk := venues.uk_time(now)).date(), hour(0), uk.tzinfo)
    if (root / order_times.TIMES).exists() and (unsaid := order_times.wordless(root, midnight)):
        said += "\n🚨 Conformance: unfilled, no word of the broker kept: " + ", ".join(unsaid)
    return said
