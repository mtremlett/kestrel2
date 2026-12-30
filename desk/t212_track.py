"""t212_track - HIS OWN TRADING 212 HOLDINGS, TRACKED (his 20 Dec 2026): each one in his live
account, with the agreed stop, R, TP1/2/3 (TP1 lifts the stop to the buy, TP2 to TP1,
TP3 sells the rest) and the shares to sell to hold a set risk. Plain code, no model, no broker."""

from __future__ import annotations

import csv
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime
from decimal import Decimal
from itertools import chain

from desk import t212
from desk.lines import Line
from desk.orders_stop import atr
from desk.store import Bar

#: The agreed stop (his 23 Dec): FLOOR ATR(WINDOW) under the highest close of the last RECENT
#: bars, or their lowest low, whichever is nearer the price.
WINDOW, FLOOR, RECENT = 14, Decimal(2), 5
MANUAL_RISK = Decimal(1000)  #: the pounds a holding may lose at its stop (his 20 Dec)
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
    #: for each take-profit the bars reached: the first high after the buy day at it, its day
    hits: tuple[tuple[Decimal, date], ...] = ()

    def lift(self, reached: int) -> Decimal:
        """THE ONE RULE of the level its stop is lifted to after `reached` take-profits."""
        cost = self.holding.cost
        return (cost - self.r, cost, self.tps[0], self.tps[1])[reached]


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


def stop_for(line: Line, seen: Sequence[Bar]) -> tuple[Decimal, Decimal]:
    """THE AGREED STOP and the ATR it was read with: the nearer the price of FLOOR ATR under the
    highest close of the last RECENT bars and their lowest low; at or under nothing is refused."""
    recent, width = seen[-RECENT:], atr(line, seen, WINDOW)
    stop = max(max(b.close for b in recent) - FLOOR * width, min(b.low for b in recent))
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
    after = [b for b in seen if b.day > held.since]
    reached = sum(any(b.high >= tp for b in after) for tp in tps)
    hits = tuple(next((b.high, b.day) for b in after if b.high >= tp) for tp in tps[:reached])
    today, width = stop_for(line, seen)
    swing, none = max(first, today), Decimal(0)
    made = Plan(held, seen[-1], width, swing, r, tps, reached, none, none, swing, hits)
    stop = max(swing, made.lift(reached)) if reached else swing  #: the first stop is in swing
    loss = held.cost - stop
    ended = reached == len(tps) or stop >= seen[-1].close  #: TP3 sells the rest, a stop hit all
    keep = Decimal(0) if ended else risk / loss if loss > 0 else held.shares
    risked, sell = max(loss, none) * held.shares, max(held.shares - keep, none)
    return replace(made, stop=stop, risk=risked, sell=sell)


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
