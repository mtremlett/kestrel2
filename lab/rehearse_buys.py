"""rehearse_buys - TOMORROW'S BUYS REHEARSED THE EVENING BEFORE, `python -m lab.rehearse_buys`.

On Mon 28 Dec 2026 the desk learnt at 05:23 that no ticket could be bought that morning. This asks
the same question while there is an evening left to mend it: tonight's hand-off (`judge_handoff`)
and the desk's own rules for buying on it (`tickets._stopped`), at tomorrow's times, on a copy.
Exit 0 and `tickets N`; 1 and `tickets 0`, with why; 2 when it could not be rehearsed.

THE COPY is the files named here and, from the two price databases, the daily bars of the lines a
ticket can ask for, read only. Tonight's close is not in yet, so a line held to the session before
has that bar carried one session on; a line further behind is left behind, and refuses. THE FENCE
(`fence`) is an audit hook. The first is set before anything is read: nothing is written under the
real data or the runner's folder. The second once the copy is made: from then on neither is opened
at all, and nothing is written but in the copy, the shared cache of rung proofs and the record. The
network is refused throughout. Not asked here: the broker, his phone, the night's own prices, and
whether main or the kept answers change before the hand-off."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sqlite3
import sys
import tempfile
from collections.abc import Iterable, Sequence
from contextlib import closing, redirect_stdout
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from urllib.parse import unquote

from desk import bars, tickets, venues
from desk.command import CAPITAL, PREFLIGHTS, ROOT
from desk.day_parts import FALL_CAUSE, FALL_SIGNED
from desk.lines import TAG, TRADED, Line
from desk.orders import Refused, Settings
from lab import (
    batch,
    bills,
    card_board,
    card_rows,
    judge_board,
    judge_final,
    judge_fresh,
    judge_handoff,
    judge_results,
    judge_ticket,
    judge_top,
    judge_trial,
)
from lab.judge_counted import KEPT_COUNTS

DESK_FILES = (
    tickets.TICKETS_ON,
    tickets.SENT_ON,
    tickets.SOLD_ON,
    str(judge_ticket.TICKETS),
    PREFLIGHTS,
    "death_lines.json",
    "halts.csv",
    "ledger.csv",
    "records.csv",
    "rates.csv",
    "sizes.csv",
    "stops.csv",
    "switch.csv",
    "cancels.csv",
    "judged.csv",
    "running.csv",
    *("fall_release.txt", FALL_CAUSE, FALL_SIGNED),
)
FILES = (
    *(Path(ROOT, name) for name in DESK_FILES),
    *(KEPT_COUNTS, judge_results.RESULTS, judge_final.VERDICTS, judge_top.TOP_KEPT),
)
STORES = (bars.HISTORY, bars.LIVE)
RUNNER = "kestrel2_runner"  #: the runner's folder, beside the data home
HAND_OFF, LATEST = time(3, 30), time(8, 45)  #: UK: the hand-off's hour, and the end of its window
TABLES_SQL = "SELECT sql FROM theirs.sqlite_master WHERE sql IS NOT NULL ORDER BY type DESC"
#: what a daily read asks of the store: the bars, and what is held, taken back or corrected
COPY_SQL = (
    "INSERT INTO bar SELECT * FROM theirs.bar WHERE venue=? AND symbol=? AND span=?",
    "INSERT INTO held SELECT * FROM theirs.held WHERE venue=? AND symbol=? AND span=?",
    "INSERT INTO withdrawn SELECT * FROM theirs.withdrawn WHERE venue=? AND symbol=? AND span=?",
    "INSERT INTO correction SELECT * FROM theirs.correction WHERE venue=? AND symbol=? AND span=?",
)
CARRY_SQL = (  #: the bar of one day given again for a later one, unless that day has its own
    "INSERT OR IGNORE INTO bar SELECT venue, symbol, span, ?, open, high, low, close, volume, "
    "source FROM bar WHERE venue=? AND symbol=? AND span=? AND at=?"
)
WRITES = os.O_WRONLY | os.O_RDWR | os.O_APPEND | os.O_CREAT | os.O_TRUNC
CHANGES = ("os.remove", "os.rename", "os.mkdir", "os.rmdir", "os.truncate", "os.utime", "os.link")
SOCKETS = ("socket.connect", "socket.sendto", "socket.sendmsg", "socket.getaddrinfo")
#: all a rehearsal is given of the caller's settings: no token, key or address among them
SETTINGS_GIVEN = {"PATH", "SYSTEMROOT", "TEMP", "TMP", "USERPROFILE", "LOCALAPPDATA", "COMSPEC"}


def _at(name: object) -> Path | None:
    """The file an audited call names, a database's address too; None for one already open."""
    if not isinstance(name, str | bytes | os.PathLike):
        return None
    said = os.fsdecode(name)
    if said.startswith("file:"):
        said = unquote(said[5:].partition("?")[0]).lstrip("/" if os.name == "nt" else "")
    return Path(os.path.normpath(Path(said).absolute()))


def _asked(event: str, args: tuple[object, ...]) -> list[tuple[object, bool]]:
    """Each file an audited call names, and whether it may be written by it."""
    if event == "open":
        return [(args[0], bool(int(str(args[2] or 0)) & WRITES))]
    if event == "sqlite3.connect":
        return [(args[0], "mode=ro" not in str(args[0]))]
    return [(name, True) for name in args[:2]] if event in CHANGES else []


def fence(shut: Sequence[Path], only: Sequence[Path] = ()) -> None:
    """For the rest of this process: no network, and no write under a `shut` folder. With `only`,
    nothing `shut` is opened even to read, and nothing is written outside `only`."""

    def refused(path: Path | None, writes: bool) -> bool:
        if path is None or path == _at(os.devnull):
            return False
        inside = any(path.is_relative_to(folder) for folder in shut)
        if not only:
            return inside and writes
        return inside or (writes and not any(path.is_relative_to(folder) for folder in only))

    def hook(event: str, args: tuple[object, ...]) -> None:
        if event in SOCKETS:
            raise PermissionError("a rehearsal reaches no network")
        for name, writes in _asked(event, args):
            if refused(_at(name), writes):
                raise PermissionError(f"a rehearsal may not touch {name!r}")

    sys.addaudithook(hook)


def morning_after(now: datetime) -> date:
    """The next London session whose tickets are still to be written at `now`."""
    here = now.astimezone(venues.zone("LSE", now.date()))
    first = here.date() + timedelta(days=here.time() >= LATEST)
    return venues.sessions("LSE", first, first + timedelta(days=14))[0]


def lines(copy: Path) -> set[tuple[str, str]]:
    """Each line, and its twin with dividends in, that the hand-off can ask for: the board's funds,
    the desk's own, and every fund a card in standing trades or reads."""
    found: set[Line] = {*judge_board.funds(), *TRADED, bills.RATE_LINE}
    known, mine = card_board._published(), {card_board.MARKET, card_board.CASH}
    stands = (judge_final.Verdict.PASSED.value, judge_final.Verdict.PAPER_TRIAL.value)
    for name, row in judge_results.newest(copy).items():
        if row["verdict"] in stands and name in card_board.names():
            card = card_rows.one(name, card_rows.CARDS)
            mine |= {*card.lines, *card.reads}
    for fund in mine:
        found.add(known[fund] if fund in known else card_board._listed(fund))
    return {(line.venue, line.symbol + tag) for line in found for tag in ("", TAG)}


def copy_files(real: Path, copy: Path) -> None:
    """The files named, and no other: one the desk does not have yet is not there either."""
    for part in FILES:
        if (real / part).is_file():
            (copy / part).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(real / part, copy / part)
    (copy / ROOT).mkdir(parents=True, exist_ok=True)
    for name, row in judge_results.newest(copy).items():
        if row["verdict"] != judge_final.Verdict.PASSED.value:
            continue
        opening = judge_trial._opening(real, name)
        for file in (opening, opening.with_suffix(judge_trial.YEAR_SAID)):
            if file.is_file():
                (copy / judge_trial.OPENED).mkdir(parents=True, exist_ok=True)
                shutil.copyfile(file, copy / judge_trial.OPENED / file.name)


def copy_bars(real: Path, copy: Path, wanted: Iterable[tuple[str, str]], night: datetime) -> int:
    """The daily rows of the lines wanted, from both databases, read only; how many lines have the
    last session's close carried from the one before it."""
    carried, wanted = 0, sorted(wanted)
    for name in STORES:
        if not (real / name).is_file():
            continue
        with closing(sqlite3.connect((copy / name).as_uri(), uri=True)) as store:
            store.execute("ATTACH ? AS theirs", (f"{(real / name).as_uri()}?mode=ro",))
            store.execute("BEGIN")  #: one state of the store for every line
            for (sql,) in store.execute(TABLES_SQL).fetchall():
                store.execute(sql)
            for taken in COPY_SQL:
                store.executemany(taken, [(*line, bars.DAILY) for line in wanted])
            carried += sum(_carry(store, line, night) for line in wanted)
            store.commit()
    return carried


def _carry(store: sqlite3.Connection, line: tuple[str, str], night: datetime) -> int:
    """Give a line held to the session before last that session's bar again for the last."""
    venue, _ = line
    days = venues.sessions(venue, night.date() - timedelta(14), night.date())
    before, last = [d for d in days if venues.hours(venue, d).auction <= night][-2:]
    put = (last.toordinal(), *line, bars.DAILY, before.toordinal())
    return store.execute(CARRY_SQL, put).rowcount


def rehearse(copy: Path, door: judge_fresh.Door, night: datetime, morning: date) -> tuple[int, str]:
    """Tonight's hand-off on the copy, then the desk's own rules for buying on it that morning: how
    many strategies have a ticket it may buy on, and who, or why none. The morning's pre-flight is
    taken to answer: on paper its reds only warn, and what it asks is not here to be asked."""
    root = copy / ROOT
    try:
        left_out = judge_handoff.hand(copy, door, night)
        given = tickets.handed(root)
    except (ValueError, Refused) as why:
        return 0, f"the hand-off refuses: {why}"
    with (root / PREFLIGHTS).open("a", encoding="utf-8") as kept:
        kept.write(f"PREFLIGHT {morning:%a %d %b}: taken as answered, a rehearsal\n")
    if stopped := tickets._stopped(root, given, morning, Settings(CAPITAL)):
        return 0, stopped[0]
    buys = [t.strategy for t in given.tickets if t.symbols and not t.late]
    if buys:
        return len(buys), f"{', '.join(buys)}; {len(left_out)} left out"
    if left_out:
        return 0, f"{len(left_out)} left out: {'; '.join(why[:200] for why in left_out[:3])}"
    return 0, "no strategy in standing wants a line"


def tomorrow(real: Path, now: datetime, record: Sequence[Path] = ()) -> tuple[int | None, str]:
    """Copy, shut the real folders, rehearse, and clear the copy away: the tickets, None when it
    could not be asked, and the one line. It shuts them for the rest of this process."""
    morning, shut = morning_after(now), (real, real.parent / RUNNER)
    night = datetime.combine(morning, HAND_OFF, venues.zone("LSE", morning)).astimezone(UTC)
    carried = 0

    def ask() -> tuple[int, str]:
        nonlocal carried
        fence(shut)
        copy_files(real, copy)
        carried = copy_bars(real, copy, lines(copy), night)
        fence(shut, (copy, judge_board.PROOFS, *record))
        for name in set(os.environ) - SETTINGS_GIVEN:
            del os.environ[name]
        os.environ["KESTREL2_DATA"] = str(copy)
        return rehearse(copy, judge_fresh.reader(copy, night), night, morning)

    with tempfile.TemporaryDirectory(prefix="rehearse-", ignore_cleanup_errors=True) as made:
        copy = Path(made).resolve()
        with redirect_stdout(sys.stderr):  #: the board's own words: one line here is the answer
            got = batch.attempt(ask)
    head = f"REHEARSED for {morning:%a %d %b}: tickets"
    if isinstance(got, Exception):
        return None, " ".join(f"{head} not known, {type(got).__name__}: {got}".split())[:600]
    said = " ".join(got[1].split())[:600]
    return got[0], f"{head} {got[0]}: {said} ({carried} closes carried a session)"


def main(args: Sequence[str]) -> int:
    """Rehearse once, say the line, add it to the record asked for, and give the exit status."""
    asked = argparse.ArgumentParser(prog="lab.rehearse_buys")
    asked.add_argument("--record", type=Path, help="a file to add the answer to, a row a run")
    asked.add_argument("--at", type=datetime.fromisoformat, help="the moment to rehearse from")
    given = asked.parse_args(args)
    now, record = given.at or datetime.now(UTC), [given.record.resolve()] if given.record else []
    count, line = tomorrow(Path(os.environ["KESTREL2_DATA"]).resolve(), now, record)
    row = {"at": now.isoformat(), "morning": morning_after(now).isoformat()}
    for file in record:
        with file.open("a", encoding="utf-8") as kept:
            kept.write(json.dumps(row | {"tickets": count, "said": line}) + "\n")
    sys.stdout.write(line + "\n")
    return 2 if count is None else int(count == 0)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
