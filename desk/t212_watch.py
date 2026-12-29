"""t212_watch - HIS TRADING 212 ACCOUNT WATCHED (his 20 Dec 2026): every few minutes his live
holdings and his pending stops are read (GET only) and each holding's whole state measured
(desk.t212_seen). desk.t212_one alone decides THE ONE INSTRUCTION for it; he is sent one Telegram a
holding, through the desk's one door (desk.messenger), when that changes or something happened,
and twice a trading day the table of all of them, by the same function. A level counts as told
only once it was delivered; what was not is told at the next look that can, below what is true
then, so the last word on his phone is the newest truth. Beside these, Wilder's RSI(14) and
Lambert's CCI(20) on five spans, as they enter oversold or overbought, and looks that keep failing.
Plain code, no model, and no order path: what it reads is told to him and never fed to a trading
decision."""

from __future__ import annotations

import csv
import json
import os
import sqlite3
import sys
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

from desk import bars, messenger, t212, t212_ways, venues
from desk.book_parts import keep
from desk.lines import POLLED_LINES, Line
from desk.paper import Live
from desk.spans import FIVE, SPANS, Five, Timed
from desk.store import Bar
from desk.strategy_parts import ZERO, _Wilder, rsi
from desk.t212_kept import packed, unpacked
from desk.t212_one import Kind, Mind, One, decide
from desk.t212_seen import Pending, seen
from desk.t212_track import PER_UNIT, Holding, Plan, live, plans, shown
from desk.t212_words import OLD_PRICE, aged, gone, message, tables

#: The spans he named, shortest first, each with the stored span it is read from.
TIMEFRAMES = (("5m", FIVE), ("15m", "15m"), ("1h", "1h"), ("4h", "4h"), ("1d", "daily"))
RSI_PERIOD, CCI_PERIOD = 14, 20
Priced = Bar | Five | Timed  #: a bar of any span: its high, low and close are read
RSI_LOW, RSI_HIGH = Decimal(30), Decimal(70)  #: oversold under, overbought over (his 20 Dec)
CCI_LIMIT = Decimal(100)  #: CCI oversold under -100, overbought over +100
LAMBERT = Decimal("0.015")  #: Lambert's constant, so most CCI readings fall within 100
SPAN_STALE = timedelta(days=4)  #: a span whose newest bar is older is stale: a long weekend passes
BARS_BACK = (
    2000  #: bars of a span read back, enough for both indicators across weekends and holidays
)
MINUTE, MINUTES_BACK = "1m", timedelta(days=60)  #: read back for the normal dip's 20 sessions
UNREAD = (LookupError, OSError, sqlite3.Error)  #: a store that has no bars, or is locked
LOOKS_FAILED, FAILS_TOLD = "watch_failing.csv", 3  #: looks failed in a row before he is told
MINDS, TRIES = "minds.csv", 3  #: each holding's mind; the refusals after which a look stops asking
LOST, LOST_OWED = "account record-lost", "account record-lost-owed"
STOPS_MISSED, STOPS_UNREAD = "account stops-missed", "account stops-unread"
#: Told when neither copy of the last look's record can be read.
RECORD_LOST = (
    "T212 DATA: the watch lost its record of the last look: what stands is told again, and a"
    " holding sold since then is not told: your fills are in the app"
)
WATCH_HOME = "t212_watch"  #: under the data folder: the delivery record and the last state


def rsi_of(closes: Sequence[Decimal]) -> Decimal | None:
    """Wilder's RSI(14) at the last close, or None short of fifteen closes or on a line that has
    not moved."""
    gain, loss = _Wilder(RSI_PERIOD), _Wilder(RSI_PERIOD)
    up = down = None
    for prior, close in zip(closes, closes[1:], strict=False):
        up, down = gain.add(max(close - prior, ZERO)), loss.add(max(prior - close, ZERO))
    if up is None or down is None or up == down == ZERO:
        return None
    return rsi(up, down)


def cci_of(seen: Sequence[Priced]) -> Decimal | None:
    """Lambert's CCI(20) at the last bar: its typical price less their mean, over LAMBERT times
    their mean deviation; None short of twenty bars or on a flat line."""
    typical = [(b.high + b.low + b.close) / 3 for b in seen[-CCI_PERIOD:]]
    if len(typical) < CCI_PERIOD:
        return None
    mean = sum(typical, ZERO) / CCI_PERIOD
    spread = sum((abs(t - mean) for t in typical), ZERO) / CCI_PERIOD
    return None if spread == 0 else (typical[-1] - mean) / (LAMBERT * spread)


def zones(seen: Sequence[Priced]) -> dict[str, tuple[str, Decimal]]:
    """Each indicator past its line on these bars: name -> (oversold | overbought, its value)."""
    out = {}
    index, cci = rsi_of([b.close for b in seen]), cci_of(seen)
    if index is not None and not RSI_LOW <= index <= RSI_HIGH:
        out["RSI"] = ("oversold" if index < RSI_LOW else "overbought", index)
    if cci is not None and not -CCI_LIMIT <= cci <= CCI_LIMIT:
        out["CCI"] = ("oversold" if cci < 0 else "overbought", cci)
    return out


def store_bars(home: Path, line: Line, stored: str, now: datetime) -> Sequence[Priced]:
    """A line's bars of one stored span up to now, from the one price door."""
    path = home / bars.LIVE
    if stored == "daily":
        return bars.daily(path, line)[-BARS_BACK:]
    since = now - timedelta(seconds=SPANS[stored].seconds * BARS_BACK)
    if stored == MINUTE:
        since = now - MINUTES_BACK
    if stored == FIVE:
        return bars.five(path, line, since, now)
    return bars.timed(path, line, stored, since, now)


Reader = Callable[[Line, str], Sequence[Priced]]


def _old(line: Line, newest: date, at: datetime) -> bool:
    """Whether bars of `newest` are over SPAN_STALE old and two sessions of the line's market
    have ended since: one session missed over a holiday is no fault; no calendar is old."""
    if at.date() - newest <= SPAN_STALE:
        return False
    try:
        since = venues.sessions(line.venue, newest + timedelta(1), at.date())
        ended = [d for d in since if venues.hours(line.venue, d).auction <= at]
    except ValueError:  # reason: no calendar for the venue or year: told as before
        return True
    return len(ended) >= 2


def crossings(h: Holding, price: Decimal, line: Line, read: Reader, at: datetime) -> dict[str, str]:
    """A holding's RSI and CCI past their lines on each span he named; a span unread, short of
    bars or SPAN_STALE days old is a state of its own, told like any other, never read as calm."""
    out = {}
    for name, stored in TIMEFRAMES:
        try:
            seen, why = read(line, stored), ""
        except UNREAD as err:  # reason: one span unread is told, the rest go on
            seen, why = (), str(err)
        last = seen[-1] if seen else None
        when = last.day if isinstance(last, Bar) else last.start.date() if last else None
        if not why and len(seen) < max(RSI_PERIOD + 1, CCI_PERIOD):
            why = f"{len(seen)} bars, {max(RSI_PERIOD + 1, CCI_PERIOD)} needed"
        elif not why and when is not None and _old(line, when, at):
            why = f"the newest bar is of {when}"
        if why:
            out[f"{h.isin} {name} unread"] = f"T212 DATA: {h.ticker} {name} RSI/CCI not read: {why}"
            continue
        for ind, (zone, value) in zones(seen).items():
            out[f"{h.isin} {name} {ind} {zone}"] = (
                f"T212 {ind} {zone.upper()}: {h.ticker} {name} {ind} {value:.1f},"
                f" price {shown(price, h.unit)}"
            )
    return out


def quoted(
    line: Line, ask: Callable[[Line], Live], fallback: Decimal, at: datetime
) -> tuple[Decimal, str]:
    """A held line's price from the paper broker's read-only live quote, with its age in seconds
    and its source; the price it had, and words saying no live quote came, when none does."""
    try:
        got = ask(line)
    except (ValueError, OSError) as err:  # reason: told in the words; the price it had stands
        return fallback, f"{line.symbol}: no live quote came ({err}); the price it had is used"
    if got.last is None:
        return fallback, f"{line.symbol}: no live quote came (no last price); the price it had"
    seconds = max(int((at - got.received).total_seconds()), 0)
    return got.last, f"{line.symbol}: live quote {seconds} seconds old, {got.source}"


def account(why: str, was: Mapping[str, str]) -> dict[str, str]:
    """That his pending stops cannot be read, for the whole account: told from the second look in a
    row, so that one refusal is no message."""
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
    """What to tell of the account and of RSI and CCI: each state new since the last look, and his
    stops read again."""
    told = {k: words for k, words in is_.items() if words and k not in was}
    if STOPS_UNREAD in was and STOPS_UNREAD not in is_:
        told[f"{STOPS_UNREAD} over"] = "T212 DATA: your pending stops are read again"
    return told


def tell(
    folder: Path,
    messages: Iterable[tuple[str, str, str]],
    post: messenger.Post,
    at: datetime,
) -> tuple[int, list[str]]:
    """Each (key, name, words) through the one door: how many went, and the keys it refused."""
    sent, refused, waiting = 0, list[str](), list(messages)
    while waiting and len(refused) < TRIES:
        key, name, words = waiting.pop(0)
        try:
            messenger.send(folder, at, name, words, post)
            sent += 1
        except messenger.Undelivered as err:  # reason: told again at the next look, never lost
            refused.append(key)
            sys.stdout.write(f"{key}: {err}\n")
        except (
            UNREAD
        ) as err:  # reason: the record is locked: one wait, and all told at the next look
            refused.append(key)
            sys.stdout.write(f"{key}: {err}\n")
            break
    return sent, [*refused, *(key for key, _, _ in waiting)]


def _copy(path: Path) -> Path:
    """Where the second copy of a record is kept, for when the first cannot be read or replaced."""
    return path.with_name(f"{path.stem}.copy.csv")


def _found(path: Path) -> list[Path]:
    """The copies held of a record, the newest first; before 22 Dec 2026 it was one JSON file."""
    both = [p for p in (path, _copy(path)) if p.is_file()]
    old = path.with_suffix(".json")
    ordered = sorted(both, key=lambda p: p.stat().st_mtime_ns, reverse=True)
    return ordered or [old] * old.is_file()


def _held(path: Path) -> dict[str, Any] | None:
    """A record of the watch's own, a key and its value a row: the newest copy that can be read,
    None when none can. One of no bytes was cut short: a record of nothing still holds its mark."""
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
    """The record written whole, twice, through the desk's one keeper: one that is open elsewhere
    leaves the other, so what was told is not told again. Neither written is raised."""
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
    """His pending sales by ISIN, those at a stop and those at a limit, each its level in the
    store's units and its shares. None with the reason when Trading 212 will not give them, so
    stops unread are never stops missing."""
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
    """Each holding's ticker and mind as the last look left them, by ISIN; one that does not come
    back whole is begun again."""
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
    """What one look found: each holding's one answer and how old its price is, by ISIN; the states
    of the account and of RSI and CCI; and the holdings that left the account."""

    ones: dict[str, tuple[One, tuple[str, str]]]
    states: dict[str, str]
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
    """His account read once and each holding decided, and the lines whose daily bars were not read.
    His stops come before his holdings: one that fires in between is never a stop missing."""
    sales, why = pending(client)
    held, now = live(client)
    made, unread = _planned(held, lines, daily)
    ones, states = {}, account(why, told)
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
        ones[h.isin] = (one, aged(line, bars_, at))
        states |= crossings(h, price, line, read, at) if line else {}
    return Looked(ones, states, {k: v for k, v in was.items() if k not in ones}), unread


def _messages(look: Looked, told: Mapping[str, str], at: datetime) -> list[tuple[str, str, str]]:
    """What he is to be told now, the most urgent first: each holding once, those that left, his
    stops unread, and the RSI and CCI last. Each is its key, its message's name and its words."""
    kinds, out = list(Kind), []
    news = [
        (i, one, age) for i, (one, age) in look.ones.items() if one.news and age[0] != OLD_PRICE
    ]
    for isin, one, age in sorted(news, key=lambda n: kinds.index(n[1].order.kind)):
        out.append((isin, message(one, age)))
    out += [(isin, gone(ticker, mind.owed, at)) for isin, (ticker, mind) in look.left.items()]
    for key, words in sorted(new(told, look.states).items(), key=lambda k: k[0][:7] != "account"):
        out.append((key, _dated(key, words, look)))
    return [(key, f"t212 {key} {at:%Y%m%d%H%M}", words) for key, words in out]


def _dated(key: str, words: str, look: Looked) -> str:
    """The words of an RSI or a CCI with how old the price is, first when LATE."""
    pair = look.ones.get(key.split()[0])
    return f"{pair[1][0]}{words}\n{pair[1][1]}" if pair else words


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
    stale = {isin for isin, (_, age) in look.ones.items() if age[0] == OLD_PRICE}
    after = {
        isin: (one.seen.held.ticker, one.after(isin not in refused))
        for isin, (one, _) in look.ones.items()
        if isin not in stale
    }
    after |= {isin: was[isin] for isin in stale if isin in was}
    after |= {isin: pair for isin, pair in look.left.items() if isin in refused}
    _keep(record, {isin: [ticker, packed(mind)] for isin, (ticker, mind) in after.items()})
    states = {k: w for k, w in look.states.items() if k not in refused}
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
    """A look counts as failed until it ends well, so one killed at its time limit counts too: after
    FAILS_TOLD in a row he is told, once an hour, that no signal comes: silence is never calm."""
    was = _kept(folder / LOOKS_FAILED)
    count, since = int(was.get("count", 0)), str(was.get("since") or at.isoformat())
    why = str(was.get("why", "")) or "it did not end"
    now = {"count": count + 1, "since": since, "why": "", "back": was.get("back", False)}
    _keep(folder / LOOKS_FAILED, now)
    if count >= FAILS_TOLD:
        words = (
            f"T212 WATCH FAILED {count} looks running, so do NOT count on its signals: watch your"
            f" stops in the app. The last one: {why}"
        )
        name = f"t212 watch failed since {since}, {at:%Y%m%d%H}"  #: each run of failures its own
        tell(folder, [("watch failed", name, words)], post, at)


def ended(folder: Path, post: messenger.Post, at: datetime) -> None:
    """The look begun ended well; after an alarm he is told that signals are back, and is told
    again at the next good look when that was not delivered."""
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
    """THE COMMAND, `python -m desk.t212_watch`, run every few minutes by his scheduled task. With
    the word COMPARE it only says how the two ways of moving a stop did (desk.t212_ways)."""
    if list(words) == ["COMPARE"]:
        held = [ln for ln in POLLED_LINES if ln.isin]
        sys.stdout.write(t212_ways.compared(held, lambda ln: bars.daily(home / bars.LIVE, ln)))
        return 0
    now, folder, post = datetime.now(UTC), home / WATCH_HOME, messenger.telegram(env)
    lines = {ln.isin: ln for ln in POLLED_LINES if ln.isin}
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
            lambda ln: bars.daily(home / bars.LIVE, ln),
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
