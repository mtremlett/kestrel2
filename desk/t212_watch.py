"""t212_watch - HIS TRADING 212 ACCOUNT WATCHED (his 20 Dec 2026), GET only: every few minutes
each holding is measured (desk.t212_seen) and given ONE INSTRUCTION (desk.t212_one), told once
delivered; a table twice a day; RSI and CCI (desk.t212_readings); failing looks. No model, no
order path: what it reads never feeds a trade."""

from __future__ import annotations

import csv
import json
import os
import sys
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

from desk import bars, messenger, t212, t212_readings, t212_ways
from desk.book_parts import keep
from desk.lines import POLLED_LINES, Line
from desk.paper import Live
from desk.spans import FIVE, SPANS, Timed
from desk.store import Bar
from desk.t212_kept import packed, unpacked
from desk.t212_one import Kind, Mind, One, decide
from desk.t212_readings import UNREAD, Priced, Reader
from desk.t212_seen import Pending, seen
from desk.t212_track import PER_UNIT, Holding, Plan, live, plans
from desk.t212_words import OLD_PRICE, aged, gone, message, tables

BARS_BACK = 2000  #: bars of a span read back: both indicators, across weekends and holidays
MINUTE, MINUTES_BACK = "1m", timedelta(days=60)  #: read back for the normal dip's 20 sessions
LOOKS_FAILED, FAILS_TOLD = "watch_failing.csv", 3  #: looks failed in a row before he is told
MINDS, TRIES = "minds.csv", 3  #: each holding's mind; the refusals after which a look stops asking
LOST, LOST_OWED = "account record-lost", "account record-lost-owed"
STOPS_MISSED, STOPS_UNREAD = "account stops-missed", "account stops-unread"
RECORD_LOST = (
    "T212 DATA: the watch lost its record of the last look: what stands is told again, and a"
    " holding sold since then is not told: your fills are in the app"
)
WATCH_HOME = "t212_watch"  #: under the data folder: the delivery record and the last state


def store_bars(home: Path, line: Line, stored: str, now: datetime) -> Sequence[Priced]:
    """A line's bars of one stored span up to now, from the one price door."""
    path = home / bars.LIVE
    if stored == "daily":
        return bars.daily(path, line)[-BARS_BACK:]
    back = timedelta(seconds=SPANS[stored].seconds * BARS_BACK)
    since = now - (MINUTES_BACK if stored == MINUTE else back)
    if stored == FIVE:
        return bars.five(path, line, since, now)
    return bars.timed(path, line, stored, since, now)


def quoted(
    line: Line, ask: Callable[[Line], Live], fallback: Decimal, at: datetime
) -> tuple[Decimal, str]:
    """A held line's read-only live quote, its age and source; the old price, said, without."""
    try:
        got = ask(line)
    except (ValueError, OSError) as err:  # reason: told in the words; the price it had stands
        return fallback, f"{line.symbol}: no live quote came ({err}); the price it had is used"
    if got.last is None:
        return fallback, f"{line.symbol}: no live quote came (no last price); the price it had"
    seconds = max(int((at - got.received).total_seconds()), 0)
    return got.last, f"{line.symbol}: live quote {seconds} seconds old, {got.source}"


def account(why: str, was: Mapping[str, str]) -> dict[str, str]:
    """That his pending stops cannot be read, for the account: told from the second look on."""
    if not why:
        return {}
    words = (
        "T212 DATA: your pending stops cannot be read, so whether one is missing, too low or too"
        " near is not checked; each stop level and each sale is still told. Trading 212's answer:"
        f" {why}"
    )
    second = STOPS_MISSED in was or STOPS_UNREAD in was
    return {STOPS_MISSED: "", **({STOPS_UNREAD: words} if second else {})}


def new(was: Mapping[str, str], is_: Mapping[str, str]) -> dict[str, str]:
    """Each state of account, RSI and CCI new since the last look, and stops read again."""
    told = {k: words for k, words in is_.items() if words and k not in was}
    if STOPS_UNREAD in was and STOPS_UNREAD not in is_:
        told[f"{STOPS_UNREAD} over"] = "T212 DATA: your pending stops are read again"
    return told


def tell(
    folder: Path, messages: Iterable[tuple[str, str, str]], post: messenger.Post, at: datetime
) -> tuple[int, list[str]]:
    """Each (key, name, words) through the one door: how many went, and the keys it refused."""
    sent, refused, waiting = 0, list[str](), list(messages)
    while waiting and len(refused) < TRIES:
        key, name, words = waiting.pop(0)
        try:
            messenger.send(folder, at, name, words, post)
            sent += 1
        except (messenger.Undelivered, *UNREAD) as err:  # reason: all told at the next look
            refused.append(key)
            sys.stdout.write(f"{key}: {err}\n")
            if isinstance(err, UNREAD):  #: the record is locked: one wait is enough
                break
    return sent, [*refused, *(key for key, _, _ in waiting)]


def _copy(path: Path) -> Path:
    """Where the second copy of a record is kept, for when the first cannot be read or replaced."""
    return path.with_name(f"{path.stem}.copy.csv")


def _found(path: Path) -> list[Path]:
    """The copies held of a record, the newest first; before 22 Dec 2026 it was one JSON file."""
    both = [p for p in (path, _copy(path)) if p.is_file()]
    old = path.with_suffix(".json")
    return sorted(both, key=lambda p: p.stat().st_mtime_ns, reverse=True) or [old] * old.is_file()


def _held(path: Path) -> dict[str, Any] | None:
    """A watch record's newest readable copy, None if none; a file of no bytes was cut short."""
    for one in _found(path):
        try:
            with one.open(encoding="utf-8", newline="") as rows:
                if one.suffix == ".json":
                    before: dict[str, Any] = json.load(rows)
                    return before
                found = {key: json.loads(value) for key, value in csv.reader(rows)}
            if found:
                return {key: value for key, value in found.items() if key}
            sys.stdout.write(f"{one.name} not read: it holds nothing\n")
        except (OSError, ValueError, csv.Error) as err:  # reason: said here, and the next is read
            sys.stdout.write(f"{one.name} not read: {err}\n")
    return None


def _kept(path: Path) -> dict[str, Any]:
    """The same record, empty before its first look or when no copy can be read."""
    return _held(path) or {}


def _keep(path: Path, what: Mapping[str, Any]) -> None:
    """The record written whole, twice, one open elsewhere or not; neither written is raised."""
    marked, failed_ = {"": 1, **what}, list[OSError]()
    rows = [(key, json.dumps(value, default=str)) for key, value in marked.items()]
    for one in (path, _copy(path)):
        try:
            keep(one, rows)
        except OSError as err:  # reason: the other copy stands; both lost is raised below
            failed_.append(err)
            sys.stdout.write(f"{one.name} not written: {err}\n")
    if len(failed_) == 2:
        raise failed_[0]


def pending(client: t212.Client) -> tuple[dict[str, tuple[Pending, Pending]] | None, str]:
    """His pending stop and limit sales by ISIN; None and why when T212 will not give them."""
    try:
        found, names = client.sales(), client.instruments()
    except t212.Refused as err:  # reason: told to him; his prices and fills go on
        return None, str(err)
    out = dict[str, tuple[Pending, Pending]]()
    for s in found:
        isin, unit = names.get(s.ticker, ("", ""))
        if unit in PER_UNIT:  #: a holding in any other currency is refused by desk.t212_track.live
            stops, limits = out.get(isin, ((), ()))
            one = ((s.level * PER_UNIT[unit], s.quantity),)
            out[isin] = (stops + one, limits) if s.stop else (stops, limits + one)
    return out, ""


def minds(path: Path) -> dict[str, tuple[str, Mind]]:
    """Ticker and mind by ISIN as the last look left them; one not whole is begun again."""
    out = {}
    for isin, row in _kept(path).items():
        try:
            ticker, kept = row
            out[isin] = (str(ticker), unpacked(kept))
        except (KeyError, ValueError, TypeError, ArithmeticError) as err:  # reason: begun again
            sys.stdout.write(f"{isin}: its memory not read, begun again: {err!r}\n")
    return out


def _planned(
    held: Sequence[Holding], lines: Mapping[str, Line], daily: Callable[[Line], Sequence[Bar]]
) -> tuple[list[Plan | str], list[str]]:
    """Every holding's plan, and the lines whose daily bars could not be read."""
    unread: list[str] = []

    def asked(line: Line) -> Sequence[Bar]:
        try:
            return daily(line)
        except UNREAD as err:  #: bars never held are no failure of this look: told once, as no plan
            unread.extend([line.symbol] * (not isinstance(err, LookupError)))
            raise ValueError(f"its daily bars not read: {err}") from None

    return plans(held, lines, asked), unread


@dataclass(frozen=True)
class Looked:
    """What one look found: the answers by ISIN, the states, and the holdings that left."""

    ones: dict[str, tuple[One, tuple[str, str]]]
    states: dict[str, str]
    readings: tuple[dict[str, str], dict[str, str]]
    left: dict[str, tuple[str, Mind]]


def looked(
    client: t212.Client,
    lines: Mapping[str, Line],
    read: Reader,
    daily: Callable[[Line], Sequence[Bar]],
    was: Mapping[str, tuple[str, Mind]],
    told: Mapping[str, str],
    at: datetime,
) -> tuple[Looked, list[str]]:
    """His account read once, stops before holdings, each decided; and the daily bars unread."""
    sales, why = pending(client)
    held, now = live(client)
    made, unread = _planned(held, lines, daily)
    ones, priced = {}, []
    for h, p in zip(held, made, strict=True):
        line, bars_, price = lines.get(h.isin), [], now[h.isin]
        try:
            bars_ = [b for b in read(line, MINUTE) if isinstance(b, Timed)] if line else []
        except UNREAD as err:  # reason: told by desk.t212_seen as a dip or a gap not known
            sys.stdout.write(f"{h.ticker}: one-minute bars not read: {err}\n")
        stops, limits = ((), ()) if sales is None else sales.get(h.isin, ((), ()))
        mind = was[h.isin][1] if h.isin in was else None
        state = seen(h, price, line, bars_, None if sales is None else stops, p, mind, at)
        one = decide(replace(state, limits=limits), mind)
        ones[h.isin] = (one, age := aged(line, bars_, at))
        priced.append((h, price, line, age))
    readings = t212_readings.at_look(priced, read, told, at)
    left = {k: v for k, v in was.items() if k not in ones}
    return Looked(ones, account(why, told), readings, left), unread


def _messages(look: Looked, told: Mapping[str, str], at: datetime) -> list[tuple[str, str, str]]:
    """What to tell now as (key, name, words), the most urgent first and RSI and CCI last."""
    news = [(i, o, a) for i, (o, a) in look.ones.items() if o.news and a[0] != OLD_PRICE]
    news.sort(key=lambda n: list(Kind).index(n[1].order.kind))
    out = [(isin, message(one, age)) for isin, one, age in news]
    out += [(isin, gone(ticker, mind.owed, at)) for isin, (ticker, mind) in look.left.items()]
    out += [*new(told, look.states).items(), *look.readings[1].items()]
    return [(key, f"t212 {key} {at:%Y%m%d%H%M}", words) for key, words in out]


def watch(
    folder: Path,
    client: t212.Client,
    lines: Mapping[str, Line],
    read: Reader,
    daily: Callable[[Line], Sequence[Bar]],
    post: messenger.Post,
    at: datetime,
) -> int:
    """ONE LOOK: his account read, each holding decided, what is new sent through the one door, the
    table when it is due, and what the next look must know kept. The number of holdings that could
    not be planned (each told). Daily bars not read, or a message not delivered, is raised once all
    else is told and kept: such a look has failed."""
    record, last = folder / MINDS, folder / "last.csv"
    lost = _held(record) is None and bool(_found(record))
    was, told = minds(record), _kept(last)
    look, unread = looked(client, lines, read, daily, was, told, at)
    if lost or LOST_OWED in told:
        look.states[LOST] = RECORD_LOST
    sent, refused = tell(folder, _messages(look, told, at), post, at)
    due = tables([*look.ones.values()], at)
    owed = len(refused) + len(tell(folder, [(n, n, w) for n, w in due.items()], post, at)[1])
    #: Of an old price he was told nothing to do, so what he holds as told stays as it was.
    after = {
        isin: (one.seen.held.ticker, one.after(isin not in refused))
        for isin, (one, age) in look.ones.items()
        if age[0] != OLD_PRICE
    }
    after |= {isin: was[isin] for isin in look.ones if isin in was and isin not in after}
    after |= {isin: pair for isin, pair in look.left.items() if isin in refused}
    _keep(record, {isin: [ticker, packed(mind)] for isin, (ticker, mind) in after.items()})
    states = {k: w for k, w in (look.states | look.readings[0]).items() if k not in refused}
    states.pop(LOST, None)
    states |= {LOST_OWED: ""} if LOST in refused else {}
    if f"{STOPS_UNREAD} over" in refused:
        states[STOPS_UNREAD] = told[STOPS_UNREAD]
    _keep(last, states)
    unplanned = sum(isinstance(one.seen.plan, str) for one, _ in look.ones.values())
    sys.stdout.write(
        f"{at:%Y-%m-%d %H:%M} UTC: {len(look.ones)} held, {sent} told, {unplanned} unplanned,"
        f" his stops {'not ' if STOPS_MISSED in look.states else ''}read\n"
    )
    bad = [f"the daily bars of {', '.join(unread)} not read"] if unread else []
    bad += [f"{owed} message{'s' * (owed > 1)} not delivered"] if owed else []
    if bad:
        raise ValueError("; ".join(bad))
    return unplanned


def begun(folder: Path, post: messenger.Post, at: datetime) -> None:
    """A look counts as failed till it ends well; after FAILS_TOLD he is told, once an hour."""
    was = _kept(folder / LOOKS_FAILED)
    count, since = int(was.get("count", 0)), str(was.get("since") or at.isoformat())
    now = {"count": count + 1, "since": since, "why": "", "back": was.get("back", False)}
    _keep(folder / LOOKS_FAILED, now)
    if count >= FAILS_TOLD:
        words = (
            f"T212 WATCH FAILED {count} looks running, so do NOT count on its signals: watch your"
            f" stops in the app. The last one: {was.get('why') or 'it did not end'}"
        )
        name = f"t212 watch failed since {since}, {at:%Y%m%d%H}"  #: each run of failures its own
        tell(folder, [("watch failed", name, words)], post, at)


def ended(folder: Path, post: messenger.Post, at: datetime) -> None:
    """The look ended well; after an alarm he is told signals are back, again if undelivered."""
    was, refused = _kept(folder / LOOKS_FAILED), list[str]()
    if int(was.get("count", 0)) > FAILS_TOLD or was.get("back"):
        words = "T212 WATCH BACK: your account is read again and signals reach you"
        back = ("watch back", f"t212 watch back {at:%Y%m%d%H%M}", words)
        refused = tell(folder, [back], post, at)[1]
    _keep(folder / LOOKS_FAILED, {"count": 0, "back": bool(refused)})


def failed(folder: Path, why: str) -> None:
    """Why the look begun did not end well."""
    _keep(folder / LOOKS_FAILED, {**_kept(folder / LOOKS_FAILED), "why": why})


def main(home: Path, env: Mapping[str, str], words: Sequence[str] = ()) -> int:
    """THE COMMAND, `python -m desk.t212_watch`; COMPARE only sets two stop ways side by side."""
    lines, path = {ln.isin: ln for ln in POLLED_LINES if ln.isin}, home / bars.LIVE
    if list(words) == ["COMPARE"]:
        held = [ln for ln in POLLED_LINES if ln.isin]  #: two lines may share one ISIN
        sys.stdout.write(t212_ways.compared(held, lambda ln: bars.daily(path, ln)))
        return 0
    now, folder, post = datetime.now(UTC), home / WATCH_HOME, messenger.telegram(env)
    try:
        begun(folder, post, now)
    except UNREAD as err:  # reason: a count or a message locked never stops the look itself
        sys.stdout.write(f"{LOOKS_FAILED}: {err}\n")
    try:
        client = t212.Client(t212.Side.LIVE, t212.keys(env, home / t212.KEY_FILE))
        unplanned = watch(
            folder,
            client,
            lines,
            lambda ln, span: store_bars(home, ln, span, now),
            lambda ln: bars.daily(path, ln),
            post,
            now,
        )
    except (t212.Refused, ValueError, *UNREAD) as err:
        failed(folder, str(err))
        raise
    ended(folder, post, now)
    return int(unplanned > 0)


if __name__ == "__main__":
    sys.exit(main(Path(os.environ["KESTREL2_DATA"]), os.environ, sys.argv[1:]))
