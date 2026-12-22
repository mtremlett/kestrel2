"""t212_watch - HIS TRADING 212 ACCOUNT WATCHED (his 20 Dec 2026): every few minutes his live
holdings are read (GET only), each one's agreed stop and take-profits worked out by
desk.t212_track, and Wilder's RSI(14) and Lambert's CCI(20) read on its 5-minute, 15-minute,
1-hour, 4-hour and daily bars from the price store. He is sent one Telegram, through the desk's
one door (desk.messenger), for each thing NEW since the last look: a fill (a holding new, changed
or gone), a price at or under its stop, a take-profit reached, an RSI or CCI entering oversold or
overbought. A state that holds is not told again until it has cleared. Every
message says how old its price is (his 22 Dec), and looks that keep failing are told too. Plain
code, no model, and no order path: what it reads is told to him and never fed to a trading
decision."""

from __future__ import annotations

import csv
import json
import os
import sqlite3
import sys
from collections.abc import Callable, Iterable, Mapping, Sequence
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

from desk import bars, messenger, t212
from desk.book_parts import keep
from desk.lines import POLLED_LINES, Line
from desk.spans import FIVE, SPANS, Five, Timed
from desk.store import Bar
from desk.strategy_parts import ZERO, _Wilder, rsi
from desk.t212_track import Holding, Plan, live, plans, shown, state
from desk.t212_words import dated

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
MINUTE, MINUTES_BACK = (
    "1m",
    timedelta(days=7),
)  #: read back for a price's age: a long weekend passes
UNREAD = (LookupError, OSError, sqlite3.Error)  #: a store that has no bars, or is locked
LOOKS_FAILED, FAILS_TOLD = "watch_failing.csv", 3  #: looks failed in a row before he is told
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


def states(
    held: Sequence[Holding],
    made: Sequence[Plan | str],
    now: Mapping[str, Decimal],
    lines: Mapping[str, Line],
    read: Reader,
    at: datetime,
) -> dict[str, str]:
    """Everything that stands now, each by a key and the words he is told when it is new: every
    holding's fill, planned or not (one unplanned says why), and a planned one's stop, TP and
    crossings."""
    out: dict[str, str] = {}
    for h, p in zip(held, made, strict=True):
        u, price = h.unit, now[h.isin]
        plan = f"NOT PLANNED: {p}" if isinstance(p, str) else f"stop {shown(p.stop, u)}"
        out[f"{h.isin} held {h.shares} {h.ticker}"] = (
            f"T212 FILL: {h.ticker} held {h.shares:.4f} sh at {shown(h.cost, u)}, now"
            f" {shown(price, u)}; {plan}"
            + ("" if isinstance(p, str) else f", TP1 {shown(p.tps[0], u)}")
        )
        if isinstance(p, str):  #: a state of its own: his fill was told long before
            out[f"{h.isin} unchecked"] = (
                f"T212 STOP NOT CHECKED: {h.ticker} {shown(price, u)}: {p}. No agreed stop or"
                " take-profit of it is watched until you are told so: watch it in the app"
            )
            continue
        if price <= p.stop:
            out[f"{h.isin} stop"] = (
                f"T212 STOP: {h.ticker} {shown(price, u)} at or under"
                f" its stop {shown(p.stop, u)}: sell"
            )
        hit = sum(price >= tp for tp in p.tps)
        if hit > p.reached:  #: a take-profit not yet taken: told as the plan says to act on it
            out[f"{h.isin} tp{hit}"] = (
                f"T212 TP{hit}: {h.ticker} {shown(price, u)}: {state(p, price)}"
            )
        out.update(crossings(p, price, lines[h.isin], read, at))
    return out


def crossings(p: Plan, price: Decimal, line: Line, read: Reader, at: datetime) -> dict[str, str]:
    """A holding's RSI and CCI past their lines on each span he named; a span unread, short of
    bars or SPAN_STALE days old is a state of its own, told like any other, never read as calm."""
    h, out = p.holding, {}
    for name, stored in TIMEFRAMES:
        try:
            seen, why = read(line, stored), ""
        except UNREAD as err:  # reason: one span unread is told, the rest go on
            seen, why = (), str(err)
        last = seen[-1] if seen else None
        when = last.day if isinstance(last, Bar) else last.start.date() if last else None
        if not why and len(seen) < max(RSI_PERIOD + 1, CCI_PERIOD):
            why = f"{len(seen)} bars, {max(RSI_PERIOD + 1, CCI_PERIOD)} needed"
        elif not why and when is not None and at.date() - when > SPAN_STALE:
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


def new(was: Mapping[str, str], is_: Mapping[str, str]) -> dict[str, str]:
    """What to tell: each state new since the last look, each holding no longer held, and each whose
    stop is checked again."""
    told = {k: v for k, v in is_.items() if k not in was}
    held = {k.split()[0] for k in is_ if " held " in k}
    for k in was:
        if " held " in k and k.split()[0] not in held:
            told[k + " gone"] = f"T212 FILL: {k.split()[3]} no longer held"
        if k.endswith(" unchecked") and k not in is_ and k.split()[0] in held:
            name = was[k].split(": ")[1].split()[0]
            told[k + " over"] = f"T212 STOP CHECKED AGAIN: {name}: its stop is watched again"
    return told


def ages(
    held: Sequence[Holding], lines: Mapping[str, Line], read: Reader, at: datetime
) -> dict[str, tuple[str, str]]:
    """How old each holding's price is, by ISIN: the head and the last line of its messages."""
    out = {}
    for h in held:
        line, seen = lines.get(h.isin), []
        try:
            seen = [b for b in read(line, MINUTE) if isinstance(b, Timed)] if line else []
        except UNREAD as err:  # reason: told to him as an age not known
            sys.stdout.write(f"{h.ticker}: one-minute bars not read: {err}\n")
        out[h.isin] = dated(line, seen, h.unit, at)
    return out


def _aged(key: str, words: str, aged: Mapping[str, tuple[str, str]]) -> str:
    """A state's words with how old its price is: first when LATE, and in full on the last line."""
    late, age = aged.get(key.split()[0], ("", ""))
    return f"{late}{words}\n{age}" if age else words


def tell(
    folder: Path,
    messages: Iterable[tuple[str, str, str]],
    post: messenger.Post,
    at: datetime,
) -> tuple[int, list[str]]:
    """Each (key, name, words) through the one door: how many went, and the keys it refused."""
    sent, refused, waiting = 0, list[str](), list(messages)
    while waiting:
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
            refused += [key, *(later for later, _, _ in waiting)]
            sys.stdout.write(f"{key}: {err}\n")
            break
    return sent, refused


def _copy(path: Path) -> Path:
    """Where the second copy of a record is kept, for when the first cannot be read or replaced."""
    return path.with_name(f"{path.stem}.copy.csv")


def _found(path: Path) -> list[Path]:
    """The copies held of a record, the newest first; before 22 Dec 2026 it was one JSON file."""
    both = [p for p in (path, _copy(path)) if p.is_file()]
    old = path.with_suffix(".json")
    ordered = sorted(both, key=lambda p: p.stat().st_mtime_ns, reverse=True)
    return ordered or [old] * old.is_file()


def _kept(path: Path) -> dict[str, Any]:
    """A record of the watch's own, a key and its value a row: the newest copy that can be read,
    empty before its first look or when none can."""
    for one in _found(path):
        try:
            with one.open(encoding="utf-8", newline="") as rows:
                if one.suffix == ".json":
                    before: dict[str, Any] = json.load(rows)
                    return before
                return {key: json.loads(value) for key, value in csv.reader(rows)}
        except (OSError, ValueError, csv.Error) as err:  # reason: said here, and the next is read
            sys.stdout.write(f"{one.name} not read: {err}\n")
    return {}


def _keep(path: Path, what: Mapping[str, Any]) -> None:
    """The record written whole, twice, through the desk's one keeper: one that is open elsewhere
    leaves the other, so what was told is not told again. Neither written is raised."""
    rows, failed_ = [(key, json.dumps(value, default=str)) for key, value in what.items()], []
    for one in (path, _copy(path)):
        try:
            keep(one, rows)
        except OSError as err:  # reason: the other copy stands; both lost is raised below
            failed_.append(err)
            sys.stdout.write(f"{one.name} not written: {err}\n")
    if len(failed_) == 2:
        raise failed_[0]


def _untold(is_: dict[str, str], was: Mapping[str, str], refused: Iterable[str]) -> None:
    """What was refused is left as it was before, so that it is told at the next look."""
    for key in refused:
        if key.endswith((" gone", " over")):
            is_[key.rsplit(" ", 1)[0]] = was[key.rsplit(" ", 1)[0]]
        is_.pop(key, None)


def watch(
    folder: Path,
    client: t212.Client,
    lines: Mapping[str, Line],
    read: Reader,
    daily: Callable[[Line], Sequence[Bar]],
    post: messenger.Post,
    at: datetime,
) -> int:
    """ONE LOOK: read his account, work out every state, send each new one through the one door
    and keep what was delivered as the state the next look compares with. A send Telegram refused
    is left out of the kept state, so it is told at the next look. The number of holdings that
    could not be planned (each told), so the command exits 1 on any. A daily store not read is
    raised once all else is told and kept: such a look checked no stop, and has failed."""
    held, now = live(client)
    unread: list[str] = []

    def asked(line: Line) -> Sequence[Bar]:
        try:
            return daily(line)
        except UNREAD as err:
            unread.append(line.symbol)
            raise ValueError(f"its daily bars not read: {err}") from None

    made = plans(held, lines, asked)
    kept = folder / "last.csv"
    was = _kept(kept)
    is_ = states(held, made, now, lines, read, at)
    if not was and any(p.stat().st_size for p in _found(kept)[:1]):
        is_["account record lost"] = (
            "T212 DATA: the watch lost its record of the last look: what stands is told again, and"
            " a holding sold since then is not told: check your fills in the app"
        )
    aged = ages(held, lines, read, at)
    states_ = [
        (key, f"t212 {key} {at:%Y%m%d%H%M}", _aged(key, words, aged))
        for key, words in new(was, is_).items()
    ]
    sent, refused = tell(folder, states_, post, at)
    _untold(is_, was, refused)
    _keep(kept, is_)
    unplanned = sum(isinstance(p, str) for p in made)
    sys.stdout.write(
        f"{at:%Y-%m-%d %H:%M} UTC: {len(is_)} states, {sent} told, {unplanned} unplanned\n"
    )
    if unread:
        raise ValueError(f"the daily bars of {', '.join(unread)} not read, so no stop was checked")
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


def orders_readable(client: t212.Client) -> str:
    """Whether his pending orders may be read, by the answer's code, and how many of each type there
    are: never a fund, a price or a number of shares. It is asked once the look is over, so its
    answer changes nothing he is told."""
    try:
        kinds = client.pending_kinds()
    except t212.Refused as err:  # reason: the refusal is the answer asked for
        code = str(err).removeprefix("Trading 212 answered ").split()[0]
        if code.isdigit():
            return f"orders readable: no, code {code}"
        if "unreachable" in str(err):
            return "orders readable: not known, no answer"
        return "orders readable: yes, code 200, but not in the shape the desk knows"
    said = ", ".join(f"{n} {kind}" for kind, n in sorted(kinds.items())) or "none"
    return f"orders readable: yes, code 200; {sum(kinds.values())} pending: {said}"


def main(home: Path, env: Mapping[str, str]) -> int:
    """THE COMMAND, `python -m desk.t212_watch`, run every few minutes by his scheduled task."""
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
    sys.stdout.write(orders_readable(client) + "\n")
    return int(unplanned > 0)


if __name__ == "__main__":
    sys.exit(main(Path(os.environ["KESTREL2_DATA"]), os.environ))
