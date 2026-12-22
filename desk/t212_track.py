"""t212_track - HIS OWN TRADING 212 HOLDINGS, TRACKED (his 20 Dec 2026): each one still open in
his exported history, with the agreed stop, R, TP1/2/3 (TP1 lifts the stop to the buy, TP2 to TP1,
TP3 sells the rest) and the shares to sell to hold a set risk. Plain code, no model, no broker."""

from __future__ import annotations

import csv
import os
import sys
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime
from decimal import Decimal
from itertools import chain
from pathlib import Path

from desk import bars, t212
from desk.lines import POLLED_LINES, Line
from desk.orders_stop import atr
from desk.store import Bar

#: The agreed stop (his 20 Dec): BUFFER ATR(WINDOW) under the latest swing low of the last LOOK
#: bars, never nearer the close than FLOOR ATR, where an ordinary day would take it.
WINDOW, FLOOR, BUFFER, LOOK = 14, Decimal(2), Decimal("0.2"), 60
MANUAL_RISK = Decimal(1000)  #: the pounds a holding may lose at its stop (his 20 Dec)
FLAT = Decimal("0.000001")  #: shares left under this after a sale are none: the export rounds
PER_UNIT = {"GBX": Decimal("0.01"), "GBP": Decimal(1)}  #: to pounds: MANUAL_RISK is pounds, no FX
APART = 3  #: a buy price this many times off its day's close is in another unit: refused


@dataclass(frozen=True)
class Fill:
    """One buy (shares above zero) or sale of his, its price in the store's units."""

    at: datetime
    isin: str
    ticker: str
    shares: Decimal
    price: Decimal
    unit: str  #: the currency the export quoted it in, so a level is shown back in it


@dataclass(frozen=True)
class Holding:
    """A line he holds: its shares, average buy price and the day of its first buy."""

    isin: str
    ticker: str
    shares: Decimal
    cost: Decimal
    since: date
    unit: str


@dataclass(frozen=True)
class Plan:
    """A holding's stop and take-profits today: `reached` is how many of the three it has hit."""

    holding: Holding
    last: Bar
    width: Decimal  #: ATR(WINDOW) today
    stop: Decimal
    r: Decimal  #: the buy price less the first stop
    tps: tuple[Decimal, Decimal, Decimal]
    reached: int
    risk: Decimal  #: pounds (or dollars) lost if the stop is hit now; none once it is above cost
    sell: Decimal  #: shares to sell to lose MANUAL_RISK at the stop; all once its plan ends
    swing: Decimal  #: the agreed stop with no lift of a take-profit


def fills(lines: Iterator[str]) -> list[Fill]:
    """His export's buys and sales read a line at a time, oldest first, tab or comma apart; a
    deposit, a dividend or any other row left out. A trade quoted in a currency not in PER_UNIT is
    refused by its row id."""
    head = next(lines)
    rows = csv.DictReader(chain([head], lines), delimiter="\t" if "\t" in head else ",")
    got = []
    for row in rows:
        action = row["Action"].strip().lower()
        side = 1 if action.endswith("buy") else -1 if action.endswith("sell") else 0
        if not side:
            continue
        unit = row["Currency (Price / share)"].strip()
        if unit not in PER_UNIT:
            raise ValueError(f"row {row['ID']}: a price in {unit!r} is not read")
        at = datetime.fromisoformat(row.get("Time (UTC)") or row["Time"])
        shares, price = Decimal(row["No. of shares"]), Decimal(row["Price / share"])
        stamp = at if at.tzinfo else at.replace(tzinfo=UTC)
        got.append(
            Fill(stamp, row["ISIN"], row["Ticker"], side * shares, price * PER_UNIT[unit], unit)
        )
    return sorted(got, key=lambda f: f.at)


def holdings(given: Iterable[Fill]) -> list[Holding]:
    """Each ISIN still held: buys average the cost, a sale lowers the shares at that cost; a
    sale of more than is held is refused by its ticker."""
    book: dict[str, Holding] = {}
    for f in given:
        was = book.get(f.isin)
        if f.shares > 0:
            n = f.shares + (was.shares if was else 0)
            cost = (f.shares * f.price + (was.shares * was.cost if was else 0)) / n
            book[f.isin] = Holding(
                f.isin, f.ticker, n, cost, was.since if was else f.at.date(), f.unit
            )
            continue
        left = (was.shares if was else Decimal(0)) + f.shares
        if was is None or left < -FLAT:
            raise ValueError(f"{f.ticker}: sold {-f.shares} with {was.shares if was else 0} held")
        if left < FLAT:
            del book[f.isin]
        else:
            book[f.isin] = replace(was, shares=left)
    return list(book.values())


def swing_low(seen: Sequence[Bar], under: Decimal) -> Decimal | None:
    """The latest swing low under a price in the last LOOK bars: a low below the two lows before
    it and the two after it (the one after, on the newest but one)."""
    seen = seen[-LOOK:]
    for i in range(len(seen) - 2, 1, -1):
        low = seen[i].low
        before, after = seen[i - 2 : i], seen[i + 1 : i + 3]
        if low < under and low < min(b.low for b in before) and low < min(b.low for b in after):
            return low
    return None


def stop_for(line: Line, seen: Sequence[Bar]) -> tuple[Decimal, Decimal]:
    """THE AGREED STOP and the ATR it was read with: BUFFER ATR under the latest swing low,
    never nearer the close than FLOOR ATR; a stop at or under nothing is refused by name."""
    close, width = seen[-1].close, atr(line, seen, WINDOW)
    low = swing_low(seen, close)
    under = close - FLOOR * width
    stop = under if low is None else min(low - BUFFER * width, under)
    if stop <= 0:
        raise ValueError(f"{line.symbol}: its stop {stop:.4f} is at or under nothing")
    return stop, width


def plan(line: Line, held: Holding, seen: Sequence[Bar], risk: Decimal = MANUAL_RISK) -> Plan:
    """A holding's plan from its daily bars: R from the stop as it stood on the buy day; the
    stop today the highest of that, the agreed stop read today and the ladder's floor."""
    upto = [b for b in seen if b.day <= held.since]
    if not upto or not upto[-1].close / APART < held.cost < upto[-1].close * APART:
        raise ValueError(f"bought at {held.cost}, no bar near it on {held.since}")
    first, _ = stop_for(line, upto)
    r = held.cost - first
    if r <= 0:
        raise ValueError(f"bought at {held.cost}, at or under its first stop {first:.4f}")
    tps = (held.cost + r, held.cost + 2 * r, held.cost + 3 * r)
    high = max((b.high for b in seen if b.day > held.since), default=Decimal(0))
    reached = sum(high >= tp for tp in tps)
    floor = (first, held.cost, tps[0], tps[1])[reached]
    today, width = stop_for(line, seen)
    swing = max(first, today)
    stop = max(swing, floor)
    loss = held.cost - stop
    ended = reached == len(tps) or stop >= seen[-1].close  #: TP3 sells the rest, a stop hit all
    keep = Decimal(0) if ended else risk / loss if loss > 0 else held.shares
    return Plan(
        held,
        seen[-1],
        width,
        stop,
        r,
        tps,
        reached,
        max(loss, Decimal(0)) * held.shares,
        max(held.shares - keep, Decimal(0)),
        swing,
    )


def plans(
    held: Iterable[Holding], lines: Mapping[str, Line], read: Callable[[Line], Sequence[Bar]]
) -> list[Plan | str]:
    """Every holding's plan; one the desk holds no line or bars for is named, the rest go on."""
    out: list[Plan | str] = []
    for one in held:
        line = lines.get(one.isin)
        if line is None:
            out.append(f"{one.ticker} ({one.isin}): not a line the desk keeps prices for")
            continue
        try:
            out.append(plan(line, one, read(line)))
        except ValueError as err:  # reason: one line's fault is named, every other plan goes on
            out.append(f"{one.ticker}: {err}")
    return out


def shown(value: Decimal, unit: str) -> str:
    """A level as Trading 212 quotes it: pence for a GBX line, else pounds or dollars."""
    quoted = value * 100 if unit == "GBX" else value
    fine = 0 < quoted < 1 and round(quoted, 2) != quoted  #: a price is never cut down to 0.00
    text = f"{max(quoted, Decimal('0.0001')):.4f}" if fine else f"{quoted:,.2f}"
    return f"{text}p" if unit == "GBX" else f"{'£' if unit == 'GBP' else '$'}{text}"


def _sizing(p: Plan) -> str:
    """The line on what to sell: every share once TP3 is reached or the stop is at the close."""
    why = "TP3 reached" if p.reached == len(p.tps) else "its stop is at or over the close"
    if p.reached == len(p.tps) or p.stop >= p.last.close:
        return f"  SELL ALL {p.sell:.4f} sh: {why}"
    return f"  lost at the stop £{p.risk:,.0f}; to lose £{MANUAL_RISK:,.0f}, sell {p.sell:.4f} sh"


def live(client: t212.Client) -> tuple[list[Holding], dict[str, Decimal]]:
    """His holdings as Trading 212 holds them now, and each one's price now by ISIN, both in the
    store's units; a holding in a currency not in PER_UNIT is refused by its ticker."""
    names, held, now = client.instruments(), [], {}
    for h in client.holdings():
        isin, unit = names.get(h.ticker, ("", ""))
        if unit not in PER_UNIT:
            raise ValueError(f"{h.ticker}: a price in {unit!r} is not read")
        per, name = PER_UNIT[unit], h.ticker.split("_")[0].rstrip("l")
        held.append(Holding(isin, name, h.quantity, h.average * per, h.since.date(), unit))
        now[isin] = h.current * per
    return held, now


def state(p: Plan, price: Decimal) -> str:
    """Where a price stands against a plan: under its stop, or the highest take-profit it is at."""
    if price <= p.stop:
        return "AT OR UNDER ITS STOP: sell"
    hit = sum(price >= tp for tp in p.tps)
    if len(p.tps) in (hit, p.reached):
        return "AT TP3: sell all"
    if hit > p.reached:
        return f"AT TP{hit}: sell {('a third', 'two thirds')[hit - p.reached - 1]}, lift the stop"
    return (
        f"TP{p.reached} taken: hold to TP{p.reached + 1}"
        if p.reached
        else "between its stop and TP1"
    )


def told(made: Sequence[Plan | str], now: Mapping[str, Decimal] | None = None) -> str:
    """The report, one block a holding, with its price now and where it stands when known."""
    out = []
    for p in made:
        if isinstance(p, str):
            out.append(f"NOT PLANNED  {p}")
            continue
        h, u = p.holding, p.holding.unit
        price = (now or {}).get(h.isin)
        out.append(
            f"{h.ticker}  {h.shares:.4f} sh, bought {shown(h.cost, u)},"
            f" close {shown(p.last.close, u)} on {p.last.day}, ATR {p.width / p.last.close:.1%}\n"
            f"  STOP {shown(p.stop, u)}  R {shown(p.r, u)}  TP1 {shown(p.tps[0], u)}"
            f"  TP2 {shown(p.tps[1], u)}  TP3 {shown(p.tps[2], u)}  reached {p.reached} of 3\n"
            + _sizing(p)
            + ("" if price is None else f"\n  NOW {shown(price, u)}: {state(p, price)}")
        )
    return "\n".join(out) + "\n"


def main(home: Path, export: str, env: Mapping[str, str]) -> int:
    """THE COMMAND: `python -m desk.t212_track LIVE` reads his live account (his approval, 20 Dec;
    the runner's job every five minutes), `... <his export.csv>` his exported history; each
    holding's plan from the store under KESTREL2_DATA; exit 1 when one could not be planned."""
    lines, now = {ln.isin: ln for ln in POLLED_LINES if ln.isin}, None
    if export == "LIVE":
        held, now = live(t212.Client(t212.Side.LIVE, t212.keys(env, home / t212.KEY_FILE)))
    else:
        with Path(export).open(encoding="utf-8-sig", newline="") as rows:
            held = holdings(fills(rows))
    made = plans(held, lines, lambda line: bars.daily(home / bars.LIVE, line))
    sys.stdout.write(f"{datetime.now(UTC):%Y-%m-%d %H:%M} UTC\n" + told(made, now))
    return int(any(isinstance(p, str) for p in made))


if __name__ == "__main__":
    sys.exit(main(Path(os.environ["KESTREL2_DATA"]), sys.argv[1], os.environ))
