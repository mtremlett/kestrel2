"""slippage - WHAT THE PAPER BROKER'S FILLS COST AGAINST THE MARKET AT THEIR MOMENT, BESIDE THE
MODEL (Q2).

`orders.charges` ASSUMES half the spread and the slippage of each leg. This reads the desk's
ledger of real paper fills and measures what each lost against the market's price at the moment
it was made: the open of the store's five-minute bar holding its order's first fill moment
(`order_times.first_fills`, joined on the fill's order id), never the day's close, whose move
after the fill swamps the cost. A purchase's price over that price, a sale's that price over its
price, less one, so that a positive figure is a cost. Beside it, per line, the model's charge for
the same legs (the one cost model, at the same prices), and the gap. Only the model's spread and
slippage are set beside it: the market's price is no commission.

A fill of a symbol no traded line has (`lines.TRADED`, the zoo's lines too) is refused; an order
with no kept fill moment is named and left out, never given one; a fill whose moment has no bar
yet is counted as waiting, never dropped silently. Prints one line per line and a line of counts,
and what the closed trades have earned after every cost by strategy and by line (RB-1141): told
only, from the one reckoning (`book.round_trips`), no limit or mark moved. The zoo is a machinery
test (his 22 Nov): the pot's kept cost and those earnings leave it out, its trades told apart.
A stop sells by itself, so the pot's kept cost counts the desk's own stop sales against their level
(`stop_targets`, RB-1204), with or without a kept fill moment. Once a session after
FIRST-LIGHT has counted, it is judged on the fills inside the sixty sessions too (RB-1176).
    python -m lab.slippage            reads KESTREL2_DATA's ledger, fill times and five-minute bars
"""

from __future__ import annotations

import json
import os
import sys
from collections import defaultdict
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path

from desk import bars, book, day_parts, keeper, order_times, orders, streak, tickets
from desk.bars_read import NeverHeld
from desk.broker import Fill
from desk.lines import TRADED, Line
from desk.strategy import STRATEGIES

G2_COST_LIMIT = Decimal(
    "1.25"
)  #: the A-GATE's most a strategy's fills may cost, in times the model
LEAST_FILLS = 5  #: measured fills a strategy needs before its cost is judged
Prices = Callable[[Line, datetime], Decimal | None]  #: the market's price at a moment, if held


@dataclass(frozen=True)
class Slip:
    """One line's fills: the mean slip measured and the model's charge, both as parts of value."""

    line: Line
    fills: int
    measured: Decimal
    model: Decimal
    gaps: tuple[Decimal, ...]  #: each fill's own slip less its own charge

    @property
    def gap(self) -> Decimal:
        """Measured less modelled: positive when the broker cost more than the model said."""
        return self.measured - self.model


def slip(fill: Fill, market: Decimal) -> Decimal:
    """What one fill lost against the market's price, as a part of it; positive is a cost."""
    return fill.price / market - 1 if fill.quantity > 0 else 1 - fill.price / market


def charge(line: Line, fill: Fill) -> Decimal:
    """The model's spread and slippage on the fill's leg, as a part of its value."""
    shares = abs(fill.quantity)
    leg = orders.leg_of(fill.order_id, fill.quantity)
    got = orders.charges(line, leg, shares, fill.price, Decimal(1))
    return (got.spread + got.slippage) / (shares * fill.price)


def measure(
    fills: Sequence[Fill], moments: Mapping[str, datetime], prices: Prices
) -> tuple[tuple[Slip, ...], int, tuple[str, ...]]:
    """Each traded line's slip beside the model's, in TRADED's order (every line the desk may
    trade, the zoo's too), the fills waiting for a bar, and the orders with no kept fill moment in
    moments (by order id), named and left out."""
    by_symbol = {line.symbol: line for line in TRADED}
    found: dict[Line, list[tuple[Decimal, Decimal]]] = defaultdict(list)
    waiting, untimed = 0, dict[str, None]()
    for fill in fills:
        if fill.symbol not in by_symbol:
            raise ValueError(f"fill {fill.execution_id}: no line for {fill.symbol}")
        line = by_symbol[fill.symbol]
        if fill.order_id not in moments:
            untimed[fill.order_id] = None
            continue
        market = prices(line, moments[fill.order_id])
        if market is None:
            waiting += 1
            continue
        found[line].append((slip(fill, market), charge(line, fill)))
    rows = tuple(
        Slip(
            line,
            len(pairs),
            sum((slipped for slipped, _ in pairs), Decimal(0)) / len(pairs),
            sum((charged for _, charged in pairs), Decimal(0)) / len(pairs),
            tuple(slipped - charged for slipped, charged in pairs),
        )
        for line, pairs in sorted(found.items(), key=lambda item: TRADED.index(item[0]))
    )
    return rows, waiting, tuple(untimed)


def spread(rows: Sequence[Slip]) -> tuple[Decimal, Decimal] | None:
    """The sample standard deviation of every fill's gap and its standard error, as parts of
    value; None when fewer than two fills were measured, which have no spread."""
    gaps = [gap for row in rows for gap in row.gaps]
    if len(gaps) < 2:
        return None
    mean = sum(gaps, Decimal(0)) / len(gaps)
    spread_ = (sum(((gap - mean) ** 2 for gap in gaps), Decimal(0)) / (len(gaps) - 1)).sqrt()
    return spread_, spread_ / Decimal(len(gaps)).sqrt()


def report(rows: Sequence[Slip], waiting: int, untimed: Sequence[str] = ()) -> str:
    """One line per line, in per cent of value, the line of counts, and every fill's mean slip
    beside the model's (each line weighed by its count of fills, not by value), after the gap's
    spread and standard error: the figure set in DECISIONS, said even when no fill was measured.
    The orders left out for want of a kept fill moment are named after the counts."""
    cent = Decimal(100)
    lines = [
        f"{r.line.symbol}: {r.fills} fills, measured {r.measured * cent:.4f}% "
        f"model {r.model * cent:.4f}% gap {r.gap * cent:+.4f}%"
        for r in rows
    ]
    total = sum(r.fills for r in rows)
    lines.append(f"slippage: {total} fills on {len(rows)} lines, {waiting} waiting")
    if untimed:
        lines.append(f"no kept fill moment, left out: {', '.join(untimed)}")
    if not total:
        lines.append(f"all lines: no fill measured, {waiting} waiting")
    else:
        measured = sum(r.fills * r.measured for r in rows) * cent / total
        model = sum(r.fills * r.model for r in rows) * cent / total
        gap = measured - model
        if (said := spread(rows)) is not None:
            lines.append(
                f"gap spread {said[0] * cent:.4f}% standard error {said[1] * cent:.4f}% "
                f"over {total} fills"
            )
        lines.append(f"all lines: measured {measured:.4f}% model {model:.4f}% gap {gap:+.4f}%")
    return "\n".join(lines)


def earned(trips: Sequence[book.RoundTrip], owed: int) -> str:
    """The closed trades' pounds after every cost, cut by the opening order's strategy and by
    line, each cut beside the whole, the zoo's trades and the wiring tests' each told apart on a
    line of their own; a fill owed its day's rate is said to be left out."""
    zoo = [t for t in trips if orders.is_zoo(t.buy.order_id)]
    wiring = [t for t in trips if tickets.is_wiring(t.buy.order_id)]
    trips = [t for t in trips if t not in zoo and t not in wiring]
    whole = sum((t.profit for t in trips), Decimal(0))
    told = []
    for cut, named in (
        ("strategy", [orders.strategy_of(t.buy.order_id) for t in trips]),
        ("line", [t.buy.symbol for t in trips]),
    ):
        parts: dict[str, Decimal] = defaultdict(Decimal)
        for name, trip in zip(named, trips, strict=True):
            parts[name] += trip.profit
        each = ", ".join(f"{name} £{pounds:+.2f}" for name, pounds in sorted(parts.items()))
        sums = f"{each}; whole £{whole:+.2f} over {len(trips)} closed trades"
        said = sums if trips else "none, no closed trade"
        told.append(f"earned by {cut}, after every cost: {said}")
    for apart, whose in (
        (zoo, "the zoo's, a machinery test"),
        (wiring, "the wiring tests' tickets, a test of the desk"),
    ):
        if apart:
            pounds = sum((t.profit for t in apart), Decimal(0))
            over = f"over {len(apart)} closed trades"
            told.append(f"{whose} and no evidence: £{pounds:+.2f} {over}")
    if owed:
        told.append(f"earned: {owed} fills await their day's rate, their trades are not counted")
    return "\n".join(told)


@dataclass(frozen=True)
class Verdict:
    """One strategy's night: its measured fills, and within, over or unjudged against the limit."""

    fills: int
    verdict: str
    measured: Decimal | None  #: per cent of value; None when unjudged
    model: Decimal | None
    through: date | None = None  #: the last trading day its fills reach; None with no fills


def _weighed(rows: Sequence[Slip], least: int, through: date) -> Verdict:
    """The verdict on these rows' fills, each weighed alike; unjudged under least of them."""
    total = sum(r.fills for r in rows)
    if total < least:
        return Verdict(total, "unjudged", None, None, through)
    cent = Decimal(100)
    measured = sum(r.fills * r.measured for r in rows) * cent / total
    model = sum(r.fills * r.model for r in rows) * cent / total
    verdict = "within" if measured <= G2_COST_LIMIT * model else "over"
    return Verdict(total, verdict, measured, model, through)


def judge(
    fills: Sequence[Fill],
    moments: Mapping[str, datetime],
    prices: Prices,
    sent_by: Mapping[str, str],
    least: int,
) -> dict[str, Verdict]:
    """Each strategy's verdict from the fills of the orders it sent. A strategy with fewer than
    least measured fills is unjudged, never a pass; the rest are within or over the A-GATE's
    limit, G2_COST_LIMIT times the model's charge. An order no strategy sent is refused."""
    groups: dict[str, list[Fill]] = defaultdict(list)
    for fill in fills:
        if fill.order_id not in sent_by:
            raise ValueError(f"fill {fill.execution_id}: order {fill.order_id} has no strategy")
        groups[sent_by[fill.order_id]].append(fill)
    judged: dict[str, Verdict] = {}
    for name, own in sorted(groups.items()):
        rows, through = measure(own, moments, prices)[0], max(f.day for f in own)
        judged[name] = _weighed(rows, least, through)
    return judged


def say(name: str, got: Verdict, least: int) -> str:
    """One sentence for a strategy's verdict: its fills, mean slip, the model's charge, the gap."""
    if got.measured is None or got.model is None:
        return f"{name}: {got.fills} measured, unjudged, too few fills (least {least})"
    return (
        f"{name}: {got.fills} fills, measured {got.measured:.4f}% model {got.model:.4f}% "
        f"gap {got.measured - got.model:+.4f}%, "
        f"{got.verdict} the A-GATE's {G2_COST_LIMIT} times the model"
    )


def record(name: str, got: Verdict) -> dict[str, object]:
    """One verdict as the kept record the A-GATE's cost condition reads."""
    return {
        "strategy": name,
        "fills": got.fills,
        "verdict": got.verdict,
        "measured_pct": None if got.measured is None else str(got.measured),
        "model_pct": None if got.model is None else str(got.model),
        "limit_times_model": str(G2_COST_LIMIT),
        "through": None if got.through is None else got.through.isoformat(),
    }


def keep(path: Path, judged: Mapping[str, Verdict], pot: Verdict) -> None:
    """Write one JSON line per strategy to the desk record the A-GATE's cost condition reads,
    and beside it, in the pot's own file, the one record over every fill but the zoo's."""
    rows = [record(name, got) for name, got in judged.items()]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    path.with_name("fill_costs_pot.json").write_text(
        json.dumps(record("pot", pot)) + "\n", encoding="utf-8"
    )


def stored(home: Path) -> Prices:
    """The market's price at a moment in UTC: the open of the store's five-minute bar holding it,
    the first price of its five minutes, never one after them; None while that bar is not held."""
    path = home / keeper.HOT

    def price(line: Line, moment: datetime) -> Decimal | None:
        start = moment.replace(minute=moment.minute // 5 * 5, second=0, microsecond=0)
        held = bars.five(path, line, start, start + timedelta(minutes=5))
        return held[0].open if held else None

    return price


def _opened(path: Path, line: Line, day: date) -> Decimal | None:
    """The first saved price of the line's day in UTC; None while none is saved."""
    midnight = datetime.combine(day, time(), UTC)
    try:
        held = bars.five(path, line, midnight, midnight + timedelta(days=1))
    except (NeverHeld, FileNotFoundError):  # nothing saved: the caller counts the sale as waiting
        return None
    return held[0].open if held else None


def stop_targets(home: Path) -> list[tuple[Fill, Decimal | None]]:
    """Each stop's sale of a day as one fill, its parts at their mean price by shares, and the
    price it should have got: its kept level, or the day's first saved price where that is lower
    and the shares were bought on an earlier day. None with no level, recorded buy or price."""
    fills, levels = book.fills(home / "desk"), book.levels(home / "desk")
    by_symbol = {line.symbol: line for line in TRADED}
    bought: dict[str, date] = {}
    parts: dict[tuple[str, date], list[Fill]] = defaultdict(list)
    for fill in fills:
        if fill.quantity > 0:
            bought[fill.order_id] = min(fill.day, bought.get(fill.order_id, fill.day))
        if orders.leg_of(fill.order_id, fill.quantity) is orders.Leg.STOP:
            parts[fill.order_id, fill.day].append(fill)
    found: list[tuple[Fill, Decimal | None]] = []
    for own in parts.values():
        shares = sum(f.quantity for f in own)
        price = sum((f.price * f.quantity for f in own), Decimal(0)) / shares
        sale = replace(own[0], quantity=shares, price=price)
        level = levels.get(sale.order_id)
        buy_day = bought.get(sale.order_id.removesuffix("-stop"))
        opened = _opened(home / keeper.HOT, by_symbol[sale.symbol], sale.day)
        target = None
        if level is not None and buy_day is not None and opened is not None:
            target = min(level, opened) if buy_day < sale.day else level
        found.append((sale, target))
    return found


def _pot(
    home: Path, fills: Sequence[Fill], moments: Mapping[str, datetime], since: date = date.min
) -> Verdict:
    """The one verdict over every fill but the zoo's and the wiring tests' dated since or later,
    for the A-GATE reads it: a stop's sale against
    its target and only the desk's own, once, every other fill against the market at its moment."""
    tests = orders.is_zoo, tickets.is_wiring
    own = [f for f in fills if f.day >= since and not any(made(f.order_id) for made in tests)]
    if not own:
        return Verdict(0, "unjudged", None, None)
    others = [f for f in own if orders.leg_of(f.order_id, f.quantity) is not orders.Leg.STOP]
    rows = list(measure(others, moments, stored(home))[0])
    by_symbol = {line.symbol: line for line in TRADED}
    for sale, target in stop_targets(home):
        desks = book.side_of(sale.order_id) is book.Side.DESK
        if target is not None and desks and sale.day >= since:
            line = by_symbol[sale.symbol]
            cost, table = slip(sale, target), charge(line, sale)
            rows.append(Slip(line, 1, cost, table, (cost - table,)))
    return _weighed(rows, LEAST_FILLS, max(f.day for f in own))


def _pot_kept(home: Path, fills: Sequence[Fill], moments: Mapping[str, datetime]) -> Verdict:
    """The pot's verdict to keep: on every fill until a session after FIRST-LIGHT has counted;
    from then within only when every fill and the sixty sessions' own both are. The sixty's is
    kept, unless it alone is within: fills before the sixty never hide its cost."""
    whole = _pot(home, fills, moments)
    records = day_parts.records(home / "desk")
    run = streak.count(records)
    if not run.after_counted:
        return whole
    #: the sessions after FIRST-LIGHT, the latest sixty at most, end the records
    sixty = _pot(home, fills, moments, records[-run.after].day)
    return whole if sixty.verdict == "within" and whole.verdict != "within" else sixty


def main(env: Mapping[str, str]) -> int:
    """Measure the ledger under KESTREL2_DATA and print the report."""
    if not env.get("KESTREL2_DATA"):
        sys.exit("slippage: KESTREL2_DATA names no data folder, so there are no fills to read")
    home = Path(env["KESTREL2_DATA"])
    root = home / "desk"
    fills, moments, prices = book.fills(root), order_times.first_fills(root), stored(home)
    sys.stdout.write(report(*measure(fills, moments, prices)) + "\n")
    owed = len(book._rate_owed(root, TRADED))
    sys.stdout.write(earned(book.round_trips(root, TRADED), owed) + "\n")
    sent_by = {f.order_id: orders.strategy_of(f.order_id) for f in fills}
    judged = judge(fills, moments, prices, sent_by, LEAST_FILLS)
    for name, got in judged.items():
        sys.stdout.write(say(name, got, LEAST_FILLS) + "\n")
    unfilled = {name: Verdict(0, "not known", None, None) for name in STRATEGIES}
    keep(root / "fill_costs.jsonl", unfilled | judged, _pot_kept(home, fills, moments))
    return 0


if __name__ == "__main__":
    sys.exit(main(os.environ))
