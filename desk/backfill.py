"""backfill - A MISSING DAILY BAR, FILLED FOR ANY NAMED LINE AND DAY (R-RUNNER-224, 16 November
2026). The broker's bar first (source IBKR), the archive's (Yahoo) only for what the broker does
not give (source BACKFILL), each judged by the one store beside the bars the long database holds
and written through its one writer, only on a day it holds none. A second run writes nothing; a
day neither source gives is named, never filled, and one every source answered empty is kept
beside the database with the sources and the day asked (O231 (4)). The quality monitor calls `fill`
for every hole.
`python -m desk.backfill SYMBOL DAY...` asks the paper gateway (client 225) and the archive;
`AGAIN` asks the broker again for the last month's days from a free source (RB-1181)."""

from __future__ import annotations

import csv
import json
import os
import sys
from collections.abc import Callable, Iterable, Sequence
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from functools import partial
from pathlib import Path
from typing import Any
from urllib.request import urlopen

from desk import (
    archive,
    backfill_dollars,
    bars,
    fallbacks,
    history,
    keeper,
    paper,
    store,
    store_words,
    venues,
)
from desk.audit import BROKERS
from desk.bars import Source
from desk.lines import POLLED_LINES, POUND, Line
from desk.store import ASTRAY, Bar, Refused

Ask = Callable[[Line, date], store.Answer]  #: a source's answer for one line's one day
Asks = Sequence[tuple[Source, Ask]]  #: the sources in the order they are tried
EMPTY = "it gave no bar for the day"  #: a source's answer that holds nothing for the day
EMPTY_SETTLED = timedelta(5)  #: a session this old every source has published: kept empty
SHOWN = 3  #: holes the red line names with their sources' words; the rest are counted
EMPTY_KEPT = timedelta(28)  #: a hole kept empty is asked again after this, a transient empty undone
PULL_SOURCES = (Source.IBKR, Source.BACKFILL)  #: the intraday pulls, in rank
ASKED_AGAIN = (
    "asked again: "  #: starts the kept reason of a day the broker was asked for, not given
)


def _held(path: Path, line: Line, what: str = bars.READ) -> tuple[Bar, ...]:
    try:
        return bars.daily(path, line, what)
    except (LookupError, FileNotFoundError):  # a line never written holds nothing
        return ()


def _accepted(path: Path, line: Line, day: date, answer: store.Answer, today: date) -> Bar | str:
    """The day's bar if the one store lets it in beside the bars held on other days, judged
    as of today (the keeper's clock), else why not."""
    if isinstance(answer, Refused):
        return answer.reason
    given = [bar for bar in answer if bar.day == day]
    if not given:
        return EMPTY
    rates = keeper.pound_closes(path)
    others = [bar for bar in _held(path, line) if bar.day != day]
    kept, faults, _ = store.judge(line, [*others, *given], today, rates)
    return next((bar for bar in kept if bar.day == day), "; ".join(f.what for f in faults))


def _land(path: Path, line: Line, source: Source, got: Bar) -> bool:
    """Write the day: a day set aside takes the bar through the restating write, which lifts its
    mark and keeps the raw row in `correction`; any other day only fills. Whether it landed: the
    writer refuses an archive bar over the broker's row, and the day then stays set aside."""
    if any(held.day == got.day for held in _held(path, line, bars.UNDER)):
        with bars.writing(path, source if source.fresh else Source.ARCHIVE) as opened:
            opened.daily(line, [got])
        return all(held.day != got.day for held in _held(path, line, bars.UNDER))
    with bars.writing(path, source) as opened:
        opened.days(line, [got])
    return True


def ordered(broker: Ask, archived: Ask, local: Ask | None = None) -> Asks:
    """The sources in their order: the broker, local Stooq (when a folder is given), the archive."""
    near = ((Source.STOOQ_DAILY, local),) if local else ()
    return ((Source.IBKR, broker), *near, (Source.BACKFILL, archived))


def fill(
    path: Path, wanted: Iterable[tuple[Line, date]], asks: Asks, today: date
) -> tuple[list[str], list[str]]:
    """Each wanted day the database at path holds no bar for, filled from the first of the ordered
    (source, ask) pairs the one store accepts; lines saying what was written, and what no source
    gave (with why)."""
    wrote, named = [], []
    for line, day in wanted:
        if not venues.sessions(line.venue, day, day) or any(
            bar.day == day for bar in _held(path, line)
        ):  # a day the one calendar names shut is never asked for
            continue
        why, empty = list[str](), bool(asks)
        for source, ask in asks:
            answer = ask(line, day)
            got = _accepted(path, line, day, answer, today)
            if isinstance(got, Bar):
                if _land(path, line, source, got):
                    wrote.append(f"{line.symbol} {day}: {source.value}")
                    if why:  # a lower source filled it: the higher ones' own words are kept
                        fallbacks.keep(path, line, day, source, why)
                    break
                got = "the store would not take it over the broker's bar"
            why.append(f"{source.value}: {got}")
            empty = empty and not isinstance(answer, Refused)  # empty or judged unfit: answered
        else:
            named.append(f"{line.symbol} {day}: no source gives it ({'; '.join(why)})")
            if empty and day + EMPTY_SETTLED <= today:  # settled, every source answered
                _keep_empty(path, line, day, asks, today)
    return wrote, named


def bring(
    home: Path,
    behind: Sequence[tuple[Line, date, date]],
    kept: dict[str, dict[str, Any]],
    now: datetime,
    late: Callable[[], bool],
    cut: list[str],
) -> tuple[int, dict[str, str]]:
    """Each (line, last daily held, last ended session) filled while there is time: days written,
    and by name what was left. `kept` holds how far each line was walked, so a cut walk goes on
    from there; days no source gave are asked again once a day. A store step cut at its time is
    named in `cut`: that line's walk stops before the day, and the other lines are walked."""
    asks, today = ordered(_broker(home, now), _archive), str(now.date())
    landed, said = 0, dict[str, str]()
    for line, last, due in behind:
        name = f"{line.venue}/{line.symbol}/daily"
        state = kept.get(name, {"upto": str(last), "holes": [], "on": ""})
        after = max(last, date.fromisoformat(state["upto"]))
        again = state["holes"] if state["on"] != today else []
        days = list(venues.sessions(line.venue, after + timedelta(1), due))
        days += map(date.fromisoformat, again)
        holes, why = dict.fromkeys(state["holes"]), ""
        for day in days:
            if late():
                said[name] = f"cut short by the batch's time before {day}"
                return landed, said
            judged = max(now.date(), day + timedelta(1))  # an ended session is judged as closed
            try:
                got, lost = fill(home / keeper.HOT, [(line, day)], asks, judged)
            except (
                store_words.STORE_CUT
            ):  # the walk's mark stays before this day; the next line goes on
                cut.append(name)
                break
            landed, after, why = landed + len(got), max(after, day), "".join(lost) or why
            holes.pop(str(day), None)
            holes |= {str(day): None} if lost else {}
            kept[name] = {"upto": str(after), "holes": list(holes), "on": today}
        if why:
            said[name] = why
    return landed, said


def reset(
    path: Path, lines: Iterable[Line], asks: Asks, today: date
) -> tuple[list[str], list[str], list[str], list[str]]:
    """Each line's held days put through the store's own judgement: a day found in another unit is
    set aside (row kept, marked unread), then it and every day still set aside is asked of the
    sources in order. Says days set aside, filled, and not given (named), and the lasting moves a
    long stretch leaves (named, left for the ladder). A second run sets aside nothing."""
    rates = keeper.pound_closes(path)
    aside: list[str] = []
    filled: list[str] = []
    unfilled: list[str] = []
    lasting: list[str] = []
    for line in lines:
        held = _held(path, line)
        _, faults, _ = store.judge(line, held, today, rates)
        odd = sorted({f.day for f in faults if ASTRAY in f.what} & {b.day for b in held})
        if odd:
            with bars.writing(path, Source.ARCHIVE) as opened:
                opened.daily(line, [], withdrawn=odd)
        aside += [f"{line.symbol} {day}" for day in odd]
        lasting += [f"{line.symbol} {f.what}" for f in faults if f.lasting]
        waiting = [(line, b.day) for b in _held(path, line, bars.UNDER)]
        got, named = fill(path, waiting, asks, today)
        filled, unfilled = [*filled, *got], [*unfilled, *named]
    return aside, filled, unfilled, lasting


#: The old desk's stores' daily rows, dividends out: only the archive's as-traded ones replace them.
OLD_KINDS = frozenset(
    s for s in Source if s.value.startswith("old desk:") and "ibkr_store" not in s.value
)
LINES_A_RUN = 20  #: lines a run of `OLD` takes: each asks the archive for its whole history once


def old_days(path: Path, line: Line) -> set[date]:
    """The days a line holds from the old desk's stores, dividends out (`OLD_KINDS`)."""
    try:
        return {day for day, source in bars.by_day(path, line).items() if source in OLD_KINDS}
    except (LookupError, FileNotFoundError):  # a line never written holds no old row
        return set()


def adopt(
    path: Path, lines: Iterable[Line], whole: Callable[[Line], store.Answer], limit: int
) -> tuple[list[str], list[str]]:
    """Of the lines still holding days from the old desk's stores, the first `limit`: each asks
    `whole` once and the archive's bar replaces each such day through the one writer (old row kept
    in `correction`; the broker's day never taken). Says the lines replaced and what is named: a
    line refused, a day the archive lacks (its old row stands). A second run changes nothing."""
    replaced, named, taken = [], [], 0
    rates = keeper.pound_closes(path)
    for line in lines:
        if taken == limit:
            break
        replaced += backfill_dollars.mend(path, line, _held(path, line), OLD_KINDS, rates)
        if not (old := old_days(path, line)):
            continue
        taken += 1
        answer = whole(line)
        if isinstance(answer, Refused):
            named.append(f"{line.symbol}: the archive was refused: {answer.reason}")
            continue
        held = _held(path, line)
        given = backfill_dollars.not_dollars(line, held, answer, old, rates, named)
        if lacking := sorted(old - {bar.day for bar in given}):
            gap = f"{len(lacking)} old days the archive lacks, first {lacking[0]}"
            named.append(f"{line.symbol}: {gap}")
        if not given:
            continue
        kinds = bars.by_day(path, line)
        try:
            with bars.writing(path, Source.ARCHIVE) as opened:
                opened.daily(line, given)
        except ValueError as err:  # a history giving a day twice: none of it kept, the line named
            named.append(f"{line.symbol}: {err}")
            continue
        replaced.append(f"{line.symbol}: {len(given)} days")
        _keep_replaced(path, line, held, given, kinds)
    return replaced, named


REPLACED_FIELDS = ("symbol", "venue", "day", "old_close", "old_source", "new_close")


def replaced_at(path: Path) -> Path:
    """Where each old-store day the archive replaced is kept: beside the database, one a row."""
    return path.with_suffix(".replaced.csv")


def _keep_replaced(
    path: Path, line: Line, held: Sequence[Bar], given: Sequence[Bar], kinds: dict[date, Source]
) -> None:
    was, file = {bar.day: bar.close for bar in held}, replaced_at(path)
    new = not file.exists()
    with file.open("a", newline="", encoding="utf-8") as kept:
        out = csv.writer(kept)
        if new:
            out.writerow(REPLACED_FIELDS)
        for bar in given:
            old = (was[bar.day], kinds[bar.day].value)
            out.writerow((line.symbol, line.venue, bar.day, *old, bar.close))


def refusals(unfilled: Sequence[str]) -> str:
    """How many holes no source filled, then the first SHOWN with every source's own words (a
    refusal reads unlike an empty answer, pattern 10) and the rest counted."""
    more = f"; and {len(unfilled) - SHOWN} more" if len(unfilled) > SHOWN else ""
    return f"{len(unfilled)}: {'; '.join(unfilled[:SHOWN])}{more}" if unfilled else "0"


def answered_at(path: Path) -> Path:
    """Where the holes every source answered empty are kept: beside the database, one a line."""
    return path.with_suffix(".answered.jsonl")


def _keep_empty(path: Path, line: Line, day: date, asks: Asks, today: date) -> None:
    row = {"symbol": line.symbol, "day": str(day), "asked": str(today)}
    with answered_at(path).open("a", encoding="utf-8") as kept:
        kept.write(json.dumps({**row, "sources": [s.value for s, _ in asks]}) + "\n")


def answered(path: Path, sources: Iterable[Source], today: date) -> dict[tuple[str, date], str]:
    """Each (symbol, day) every one of the sources answered empty within EMPTY_KEPT of today, with
    when and of which, in words; a hole asked before a source was added is not among them."""
    want, file = {source.value for source in sources}, answered_at(path)
    kept: dict[tuple[str, date], str] = {}
    if not file.exists():
        return kept
    with file.open(encoding="utf-8") as rows:
        for row in rows:
            got = json.loads(row)
            if (
                want <= set(got["sources"])
                and today < date.fromisoformat(got["asked"]) + EMPTY_KEPT
            ):
                said = f"asked {got['asked']} of {' / '.join(got['sources'])}"
                kept[(got["symbol"], date.fromisoformat(got["day"]))] = said
    return kept


def _cells_at(path: Path) -> Path:
    return path.with_suffix(".cells.jsonl")


def keep_cell_empty(
    path: Path, line: Line, span: str, sources: Iterable[Source], day: date
) -> None:
    """An intraday cell every one of the sources answered empty on `day`, kept."""
    row = {"symbol": line.symbol, "span": span, "asked": str(day)}
    with _cells_at(path).open("a", encoding="utf-8") as kept:
        kept.write(json.dumps({**row, "sources": [s.value for s in sources]}) + "\n")


def keep_answers(
    path: Path,
    line: Line,
    span: str,
    sources: Sequence[Source],
    answers: Sequence[object],
    day: date,
    due: date,
    now_cell: object,
) -> None:
    """What a cell's answers prove, kept: all empty, asked on `day`; none refused and the cell
    still behind, no trade for session `due` until a newer one ends."""
    if sources and all(a.holds_none if isinstance(a, Refused) else not a for a in answers):
        keep_cell_empty(path, line, span, sources, day)
    if sources and not any(isinstance(a, Refused) for a in answers) and now_cell is not None:
        keep_cell_quiet(path, line, span, sources, due)


def cell_quiet(path: Path, symbol: str, span: str, due: date, today: date) -> bool:
    """Whether every pull source answered the cell empty on `today`, or without the bar of
    session `due` (kept by `keep_answers`)."""
    key = (symbol, span)
    return (
        key in cells_empty(path, PULL_SOURCES, today)
        or cells_quiet(path, PULL_SOURCES).get(key) == due
    )


def cells_empty(path: Path, sources: Iterable[Source], day: date) -> set[tuple[str, str]]:
    """The (symbol, span) cells all the sources answered empty on `day`: not asked again."""
    want, file = {source.value for source in sources}, _cells_at(path)
    if not file.exists():
        return set()
    with file.open(encoding="utf-8") as rows:
        got = [json.loads(row) for row in rows]
    return {
        (g["symbol"], g["span"])
        for g in got
        if g["asked"] == str(day) and want <= set(g["sources"]) and "session" not in g
    }


def keep_cell_quiet(
    path: Path, line: Line, span: str, sources: Iterable[Source], session: date
) -> None:
    """An intraday cell no source refused and none answered with the bar of `session`: kept as no
    trade until a newer session ends. Asked again as often as before: `cells_empty` skips it not."""
    row = {"symbol": line.symbol, "span": span, "asked": str(session), "session": str(session)}
    with _cells_at(path).open("a", encoding="utf-8") as kept:
        kept.write(json.dumps({**row, "sources": [s.value for s in sources]}) + "\n")


def cells_quiet(path: Path, sources: Iterable[Source]) -> dict[tuple[str, str], date]:
    """The (symbol, span) cells all the sources answered without the bar of a session, and that
    session: the newest kept."""
    want, file = {source.value for source in sources}, _cells_at(path)
    out: dict[tuple[str, str], date] = {}
    if not file.exists():
        return out
    with file.open(encoding="utf-8") as rows:
        for got in (json.loads(row) for row in rows):
            if "session" in got and want <= set(got["sources"]):
                key, kept = (got["symbol"], got["span"]), date.fromisoformat(got["session"])
                out[key] = max(kept, out.get(key, kept))
    return out


def fill_pound(path: Path, table: str, today: date) -> tuple[list[str], list[str]]:
    """The pound's sessions (first bar to before today) the database holds no rate for, filled from
    FRED's noon table as Source.FED_NOON; days written, and days the Fed gave none, named."""
    held = {bar.day for bar in _held(path, POUND)}
    if not held:
        return [], []
    rows = (row.split(",") for row in table.splitlines()[1:])
    given = {date.fromisoformat(day): Decimal(rate) for day, rate in rows if rate}
    lost = [
        d for d in venues.sessions(POUND.venue, min(held), today - timedelta(1)) if d not in held
    ]
    found = [Bar(d, given[d], given[d], given[d], given[d], 0) for d in lost if d in given]
    if found:
        with bars.writing(path, Source.FED_NOON) as opened:
            opened.days(POUND, found)
    return [f"{b.day}: {b.close}" for b in found], [str(d) for d in lost if d not in given]


FED = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DEXUSUK&cosd=1993-01-01"  #: keyless


def _fed() -> str:
    with urlopen(FED, timeout=60) as answer:  # noqa: S310 - one fixed public address
        return str(answer.read().decode("utf-8"))  # bounded: one table, 30 years of a day a line


def _broker(home: Path, now: datetime) -> Ask:
    """The broker's bar of one day, in the line's currency: its own dial, in the history
    reader's pace and quiet, and the unit it prices the line in, as it lists the line today."""

    door = paper.Door(history.CLIENT)  #: the history reader's own door, passed down

    def ask(line: Line, day: date) -> store.Answer:
        try:
            got = history.gather((line,), day + timedelta(1), day, now)
            return history.priced(home, now, got, door)[line]
        except (history.Busy, OSError) as err:  # a desk round, a closed or silent gateway
            return Refused(f"the broker was not asked for {line.symbol} {day}: {err}")

    return ask


def _archive(line: Line, day: date) -> store.Answer:
    return archive.gather(
        [line], day, lambda one, at: archive.fetch(one, at + timedelta(1), since=at)
    )[line]


def archive_whole(line: Line, today: date) -> store.Answer:
    """The archive's whole history of a line, to the day after today."""
    return archive.gather([line], today + timedelta(1), archive.fetch)[line]


def _free_days(
    path: Path, lines: Iterable[Line], since: date, today: date
) -> dict[Line, dict[date, Source]]:
    """Each line's days from since to before today held from a source that is not the
    broker's, but for those it was already asked again for and did not give."""
    done = {
        (row["symbol"], row["venue"], row["day"])
        for row in fallbacks.read(path)
        if any(why.startswith(ASKED_AGAIN) for why in row["why"])
    }
    out: dict[Line, dict[date, Source]] = {}
    for line in lines:
        try:
            held = bars.by_day(path, line)
        except (LookupError, FileNotFoundError):  # a line never written holds nothing
            continue
        free = {
            day: source
            for day, source in sorted(held.items())
            if since <= day < today
            and source not in BROKERS
            and (line.symbol, line.venue, str(day)) not in done
        }
        if free:
            out[line] = free
    return out


def _settles(answer: store.Answer) -> bool:
    """Whether an answer is the broker's last word: not one of a gateway away or silent, of
    pacing, or that the desk could not read."""
    if not isinstance(answer, Refused):
        return True
    passing = any(word in answer.reason.lower() for word in ("pacing", "cannot be read"))
    return not (history.unreached(answer) or passing)


def again(home: Path, now: datetime, asked: Iterable[Line]) -> int:
    """Every line asked for with a free-source day in the last `history.RECENT` asked of the
    broker once for that stretch: a day it gives takes the free one's place (old row kept in
    `correction`); a day it does not keeps its row, named and its reason kept. Writes the days
    replaced, then those named (exit 1)."""
    path, today = home / keeper.HOT, now.date()
    free = _free_days(path, asked, today - history.RECENT, today)
    lines, broker = list(free), history.daily(now, home)
    replaced, named = [], []
    for at in range(0, len(lines), history.MOST):
        for line, answer in broker(lines[at : at + history.MOST], today).items():
            for day, source in free[line].items():
                got = _accepted(path, line, day, answer, today)
                if isinstance(got, Bar):
                    with bars.writing(path, Source.IBKR) as opened:
                        opened.daily(line, [got])
                    if bars.by_day(path, line)[day] == Source.IBKR:
                        replaced.append(f"{line.symbol} {day}: {Source.IBKR.value}")
                    else:
                        named.append(f"{line.symbol} {day}: the store would not take the broker's")
                    continue
                named.append(f"{line.symbol} {day}: {got}")
                not_given = isinstance(answer, Refused) or got == EMPTY
                if not_given and _settles(answer):  # a bar the store refused is asked again
                    fallbacks.keep(path, line, day, source, [ASKED_AGAIN + got])
    sys.stdout.write("".join(f"{line}\n" for line in replaced))
    sys.stderr.write("".join(f"NOT REPLACED: {line}\n" for line in named))
    return int(bool(named))


def main(home: Path, now: datetime, wanted: Iterable[str]) -> int:
    """THE COMMAND: `POUND` fills the pound (the Fed), `SYMBOL DAY...` any line the keeper polls (an
    unknown symbol is refused by name, exit 1); written, then what no source gave (exit 1).
    `AGAIN` is `again` for those lines."""
    lines = {line.symbol: line for line in POLLED_LINES}
    names = list(wanted)
    if names == ["POUND"]:
        wrote, named = fill_pound(home / keeper.HOT, _fed(), now.date())
        sys.stdout.write("".join(f"{line}\n" for line in wrote))
        sys.stderr.write("".join(f"NOT FILLED: pound {day}\n" for day in named))
        return int(bool(named))
    if names[:1] == ["OLD"] and len(names) < 3:
        limit = int(names[1]) if names[1:] else LINES_A_RUN
        whole = partial(archive_whole, today=now.date())
        replaced, named = adopt(home / keeper.HOT, POLLED_LINES, whole, limit)
        sys.stdout.write("".join(f"{line}\n" for line in replaced))
        sys.stderr.write("".join(f"NOT REPLACED: {line}\n" for line in named))
        return int(bool(named))
    if names == ["UNITS"]:
        asks = ordered(_broker(home, now), _archive)
        aside, filled, unfilled, lasting = reset(home / keeper.HOT, POLLED_LINES, asks, now.date())
        told = f"set aside {len(aside)}, filled {len(filled)}, not filled {len(unfilled)}"
        sys.stdout.write(told + "\n")
        sys.stderr.write("".join(f"NOT FILLED: {line}\n" for line in [*unfilled, *lasting]))
        return int(bool(unfilled))
    if names == ["AGAIN"]:
        return again(home, now, POLLED_LINES)
    if len(names) % 2:
        raise ValueError(f"SYMBOL DAY pairs are asked for, not {names}")
    pairs = list(zip(names[::2], names[1::2], strict=True))
    unknown = [symbol for symbol, _ in pairs if symbol not in lines]
    if unknown:
        sys.stderr.write(f"UNKNOWN SYMBOL: {', '.join(unknown)} is not a line the keeper polls\n")
        return 1
    asked = [(lines[symbol], date.fromisoformat(day)) for symbol, day in pairs]
    wrote, named = fill(home / keeper.HOT, asked, ordered(_broker(home, now), _archive), now.date())
    sys.stdout.write("".join(f"{line}\n" for line in wrote))
    sys.stderr.write("".join(f"NOT FILLED: {line}\n" for line in named))
    return int(bool(named))


if __name__ == "__main__":
    sys.exit(main(Path(os.environ["KESTREL2_DATA"]), datetime.now(UTC), sys.argv[1:]))
