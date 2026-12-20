"""t212_watch - HIS TRADING 212 ACCOUNT WATCHED (his 20 Dec 2026): every few minutes his live
holdings are read (GET only), each one's agreed stop and take-profits worked out by
desk.t212_track, and Wilder's RSI(14) and Lambert's CCI(20) read on its 5-minute, 15-minute,
1-hour, 4-hour and daily bars from the price store. He is sent one Telegram, through the desk's
one door (desk.messenger), for each thing NEW since the last look: a fill (a holding new, changed
or gone), a price at or under its stop, a take-profit reached, an RSI or CCI entering oversold or
overbought. A state that holds is not told again until it has cleared. Plain code, no model, and
no order path: what it reads is told to him and never fed to a trading decision."""

from __future__ import annotations

import json
import os
import sys
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from desk import bars, messenger, t212
from desk.lines import POLLED_LINES, Line
from desk.spans import FIVE, SPANS, Five, Timed
from desk.store import Bar
from desk.strategy_parts import ZERO, _Wilder, rsi
from desk.t212_track import Holding, Plan, live, plans, shown, state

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
        if isinstance(p, str):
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
        except (LookupError, OSError) as err:  # reason: one span unread is told, the rest go on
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
    """What to tell: each state new since the last look, and each holding no longer held."""
    told = {k: v for k, v in is_.items() if k not in was}
    held = {k.split()[0] for k in is_ if " held " in k}
    for k in was:
        if " held " in k and k.split()[0] not in held:
            told[k + " gone"] = f"T212 FILL: {k.split()[3]} no longer held"
    return told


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
    could not be planned (each told in its fill), so the command exits 1 on any."""
    held, now = live(client)
    made = plans(held, lines, daily)
    kept = folder / "last.json"
    text = kept.read_text(encoding="utf-8") if kept.is_file() else "{}"  # bounded: a few states
    was = json.loads(text)
    is_ = states(held, made, now, lines, read, at)
    sent = 0
    for key, words in new(was, is_).items():
        try:
            messenger.send(folder, at, f"t212 {key} {at:%Y%m%d%H%M}", words, post)
            sent += 1
        except messenger.Undelivered as err:  # reason: told again at the next look, never lost
            if key.endswith(" gone"):  #: the holding is kept as held, so its going is told again
                is_[key.removesuffix(" gone")] = was[key.removesuffix(" gone")]
            is_.pop(key, None)
            sys.stdout.write(f"{key}: {err}\n")
    folder.mkdir(parents=True, exist_ok=True)
    kept.write_text(json.dumps(is_, indent=1), encoding="utf-8")  #: its one writer and reader
    unplanned = sum(isinstance(p, str) for p in made)
    sys.stdout.write(
        f"{at:%Y-%m-%d %H:%M} UTC: {len(is_)} states, {sent} told, {unplanned} unplanned\n"
    )
    return unplanned


def main(home: Path, env: Mapping[str, str]) -> int:
    """THE COMMAND, `python -m desk.t212_watch`, run every few minutes by his scheduled task."""
    client = t212.Client(t212.Side.LIVE, t212.keys(env, home / t212.KEY_FILE))
    now = datetime.now(UTC)
    lines = {ln.isin: ln for ln in POLLED_LINES if ln.isin}
    post = messenger.telegram(env)
    return int(
        watch(
            home / WATCH_HOME,
            client,
            lines,
            lambda ln, span: store_bars(home, ln, span, now),
            lambda ln: bars.daily(home / bars.LIVE, ln),
            post,
            now,
        )
        > 0
    )


if __name__ == "__main__":
    sys.exit(main(Path(os.environ["KESTREL2_DATA"]), os.environ))
