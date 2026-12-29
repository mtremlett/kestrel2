"""day_told - THE MONEY TOLD TO HIM BESIDE THE DAY'S PROFIT, NEVER IN IT: a fall from the book's
highest point (BIC-05), what the currency's move made apart from trading (BIC-04), and the
interest idle cash earned at the risk-free rate (BIC-03); last week's blocked signals; and why a
day did not count, with the count by cause (RB-572)."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Mapping, Sequence
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from desk import book, book_parts2, day_money, goflat, halt, missed, venues
from desk.day_parts import Clause, Record, records, standing
from desk.lines import Line
from desk.orders import Leg, Settings, charges, pennies
from desk.risk import fall_limit, sale_due
from desk.store import Bar


def _peak_fall(root: Path, day: date, settings: Settings, tell: book.Tell | None) -> None:
    """A FALL FROM THE BOOK'S HIGHEST POINT (BIC-05, AG-05) AT THE GATE'S LIMIT IS TOLD TO HIM and
    buys stay refused; a quarter of capital raises the go-flat flag once: every line sold."""
    held, say = (
        standing(root, day),
        tell or (lambda *_: None),
    )  #: the flag never waits on a listener
    if fall_limit(held, settings.capital, settings.peak_fall) is not None:
        say(f"peak fall {day}", f"DRAWDOWN HALT: £{held.fall} below its high; buys refused.")
    flag, due = root / goflat.FLAG, sale_due(held, settings.capital)
    if due is not None and not flag.exists():
        flag.write_text(f"{day}\n", "utf-8")
        say(f"quarter fall {day}", f"WHOLE-BOOK SALE called: {due}.")


def _currency(
    root: Path, archive: Mapping[Line, Sequence[Bar]], day: date, tell: book.Tell | None
) -> None:
    """BIC-04: what the closed trades so far owe to the currency's move, told apart from what
    they made by trading, and what the open holdings owe it; told only when there is some."""
    if tell is None:
        return
    split = day_money.fx_split(root, archive, day, book.pounds_per(root))
    if split is None:
        return  #: nothing has traded, or a fill's day's rate was never kept
    gain, trading, held = split
    if gain or held:
        tell(
            f"currency {day}",
            f"CURRENCY: £{gain} of the gross is the currency, £{trading} trading; "
            f"£{held:.2f} on open holdings.",
        )


BANK_RATE = "bank-rate.txt"


def bank_rates(root: Path, day: date) -> list[tuple[date, Decimal]]:
    """RB-521: the Bank Rates kept on or before the day, oldest first, as (its date, the yearly
    rate), from lines of a date then the rate in per cent; empty when none is kept."""
    path, kept = root / BANK_RATE, list[tuple[date, Decimal]]()
    if path.exists():
        with path.open(encoding="utf-8") as lines:
            kept = [
                (date.fromisoformat(w[0]), Decimal(w[1]) / 100) for r in lines if (w := r.split())
            ]
    return sorted(k for k in kept if k[0] <= day)


def _interest(
    root: Path,
    archive: Mapping[Line, Sequence[Bar]],
    day: date,
    settings: Settings,
    tell: book.Tell | None,
) -> None:
    """BIC-03: what the capital's idle cash earned from the first fill to this day, each stretch
    at the Bank Rate in force then, told once a day beside the profit, not in it (day_parts
    reconcile: neither the ledger nor the broker holds it). Days before the first kept rate earn
    none told; with no Bank Rate kept, no pounds are told, only that."""
    if tell is None or not (fills := book.fills(root)):
        return  #: nobody to tell, or nothing has traded: the sum is not made
    first, kept = min(f.day for f in fills), bank_rates(root, day)
    if not kept:
        tell(f"interest {day}", f"INTEREST: no Bank Rate is kept, so none is told since {first}.")
        return
    earned = day_money.kept_interest(
        root, archive, day, book.pounds_per(root), settings.capital, kept
    )
    start = max(first, kept[0][0])
    if earned is not None and earned > 0:  #: None: a fill's day has no rate, so none is told
        tell(
            f"interest {day}",
            f"INTEREST: £{earned:.2f} earned on idle cash since {start}, at the Bank Rate "
            f"{kept[-1][1] * 100:.2f}% read {kept[-1][0]}.",
        )


WEEK_TOLD = "blocked-week-told-"  #: then that week's Monday: its list has been told


def _blocked_week(
    root: Path, archive: Mapping[Line, Sequence[Bar]], day: date, tell: book.Tell | None
) -> None:
    """ROW 252: on a week's first trading day, last week's signals each blocker stopped whole, a
    missing price (UNREAD) apart from a risk limit (GATE), the gate's limit by limit; then the
    missed winners by name; with them the buys too small for their costs. Told only: nothing is
    loosened, no buy refused. RB-1146: by the week's first round with a list, never again
    that week, a desk started again included."""
    monday = day - timedelta(days=day.weekday())
    before, mark = (monday, day - timedelta(days=1)), root / f"{WEEK_TOLD}{monday}"
    if mark.exists():
        return
    if tell is None or any(venues.sessions(v, *before) for v in {x.venue for x in archive}):
        return
    days = [monday - timedelta(days=n) for n in range(1, 8)]
    lists = [(on, halt.morning(root, on)) for on in days if halt.stopped(root, on) is not None]
    whole = {b: [(on, x) for on, f in lists for x in f[b] if x.filled == 0] for b in halt.Blocker}
    words = ", ".join(
        f"{b.name} {len(got)} ({b.value}{_since(archive, got, day, b)})"
        for b, got in whole.items()
        if got
    )
    won = _winners(root, archive, days, day - timedelta(days=1))
    small = _too_small(root, archive, days)
    if words or won or small:
        faults = [x.order_id for _, x in whole[halt.Blocker.UNREAD]]
        fault = f"; data fault: {', '.join(faults)}" if faults else ""
        tell(
            f"blocked {monday}",
            f"BLOCKED last week, signals by rule: {words or 'none'}{fault}.{won}{small}",
        )
        mark.touch()  #: after the telling: one that raised is told by the next round


def _too_small(root: Path, archive: Mapping[Line, Sequence[Bar]], days: Sequence[date]) -> str:
    """Those days' filled buys whose costs in and out, at the price and rate kept with the size,
    pass the pounds risked to the first stop: the five costliest for their risk named, the rest
    counted; "" where none. A buy with no size kept is in neither count; one whose line the
    archive no longer holds cannot be priced, and is said."""
    lines, kept = {x.symbol: x for x in archive}, book_parts2._sizes(root)
    bought = Counter[tuple[str, str]]()
    for f in book.fills(root):
        if f.quantity > 0 and f.day in days and f.order_id in kept:
            bought[f.order_id, f.symbol] += f.quantity
    small, unpriced = list[tuple[Decimal, str, Decimal, Decimal]](), list[str]()
    for (order_id, symbol), shares in bought.items():
        if symbol not in lines:
            unpriced.append(symbol)
            continue
        price, fx, stop = map(Decimal, kept[order_id][2:5])
        trip = (charges(lines[symbol], leg, shares, price, fx) for leg in (Leg.BUY, Leg.SALE))
        cost, risk = sum((c.total for c in trip), Decimal(0)), shares * (price - stop) * fx
        if cost > risk:
            small.append((cost / risk, symbol, cost, risk))
    named = [
        f"{symbol} cost £{pennies(cost)} to risk £{pennies(risk)}"
        for _, symbol, cost, risk in sorted(small, reverse=True)[:5]
    ]
    more = f", and {len(small) - 5} more" if len(small) > 5 else ""
    said = f" {len(small)} of {len(bought)} buys too small for their costs in and out: "
    said = said + f"{', '.join(named)}{more}." if small else ""
    lost = f" Not judged for size, no line: {', '.join(unpriced)}." if unpriced else ""
    return said + lost


def _winners(
    root: Path, archive: Mapping[Line, Sequence[Bar]], days: Sequence[date], upto: date
) -> str:
    """MSG-13: the signals of those days that filled nothing and whose line has since risen, the
    five largest rises by name, the rest counted; "" where none rose."""
    got = (m for on in days for m in missed.missed(root, on, archive, upto) if m.move > 0)
    won = sorted(got, key=lambda m: -m.move)
    named = [f"{m.symbol} {m.strategy} +{m.move:.1f}% ({m.blocker.name})" for m in won[:5]]
    more = f", and {len(won) - 5} more" if len(won) > 5 else ""
    return f" Missed winners: {', '.join(named)}{more}." if won else ""


def _limit(stopped: halt.Blocked) -> str:
    """The limit a gate refusal met, in its own words: its order's name and line left out, and
    its numbers (not one that names a thing, as 200-day does)."""
    symbol = re.escape(stopped.order_id.split("-", 2)[-1])
    words = re.sub(rf"^\S*-\S*: |\b{symbol}\b", "", stopped.reason)
    words = re.sub(r"\d+(?:[.,:]\d+)*(?![.,:]?\d|-[a-z])%?", "", words)
    return " ".join(words.split()) or "no words kept"


def _since(
    archive: Mapping[Line, Sequence[Bar]],
    got: Sequence[tuple[date, halt.Blocked]],
    told: date,
    blocker: halt.Blocker,
) -> str:
    """What a blocker's stopped signals did since: the gate's told limit by limit, each saying
    whether stopping them saved or cost money."""
    if blocker is halt.Blocker.UNREAD:
        return ""  #: a line stopped unread has no figure
    if blocker is not halt.Blocker.GATE:
        return f"; {_how_they_did(archive, got, told)[0]}"
    limits = dict[str, list[tuple[date, halt.Blocked]]]()
    for on, x in got:
        limits.setdefault(_limit(x), []).append((on, x))
    said = ""
    for words, its in sorted(limits.items()):
        since, mean = _how_they_did(archive, its, told)
        worth = ", cost" if mean and mean > 0 else ", saved" if mean and mean < 0 else ""
        said += f"; {words}: {len(its)}, {since}{worth}"
    return said


def _how_they_did(
    archive: Mapping[Line, Sequence[Bar]],
    got: Sequence[tuple[date, halt.Blocked]],
    told: date,
) -> tuple[str, Decimal | None]:
    """The mean change in per cent of the lines stopped, from the last close before the morning
    to the last close before the day told; one with no such two closes is not priced."""
    by_symbol = {line.symbol: bars for line, bars in archive.items()}
    moves = list[Decimal]()
    for on, x in got:
        bars = by_symbol.get(x.order_id.split("-", 2)[-1], ())
        then = [b.close for b in bars if b.day < on]
        now = [b.close for b in bars if b.day < told]
        if then and now and then[-1]:
            moves.append((now[-1] / then[-1] - 1) * 100)
    unpriced = len(got) - len(moves)
    mean = sum(moves, Decimal()) / len(moves) if moves else None
    said = "none priced" if mean is None else f"{mean:+.1f}%"
    return f"since: {said}" + (f", {unpriced} not priced" if unpriced else ""), mean


BOOK, PRICE = "the book was not the broker's", "its profit could not be worked out"
HALT, UNSENT = "a halt was in force", "no order was sent"
CUT_OFF = "its orders were stopped"
UNNAMED = "a cause the desk has no words for"  #: a clause added without its own here
UNKEPT = "its reason is not on the halts' record"
SINCE, LONGEST = date(2026, 12, 1), 160  #: the count's first day; a halt's reason, cut to so many
UNPRICED = (day_money.NO_CLOSE_OWED, day_money.NO_RATE_OWED, day_money.LEFT_LINES)


def differ(record: Record) -> list[str]:
    """The lines whose shares or stops were not the broker's: not those only lacking a price."""
    return [name for name in record.mismatches if not name.endswith(UNPRICED)]


def _causes(record: Record) -> list[str]:
    """What a day that did not count failed, first the one it is counted under; never none."""
    unpriced = len(differ(record)) < len(record.mismatches)
    failed = {
        BOOK: bool(differ(record)),
        PRICE: unpriced,
        HALT: Clause.HALT not in record.clauses,
        UNSENT: Clause.SENT not in record.clauses,
        CUT_OFF: Clause.UNSTOPPED not in record.clauses,
    }
    return [cause for cause, it_did in failed.items() if it_did] or [UNNAMED]


def _halts(root: Path, record: Record) -> str:
    """The halts in force that day: each reason once, as cut to one short line, after every
    moment a halt was called for it (RB-705)."""
    said, kept = dict[str, list[str]](), halt.kept(root)
    for at in sorted(set(record.halted)):
        when = f"{'' if at.date() == record.day else f'{at:%a %d %b} '}{at:%H:%M} UTC"
        whys = [" ".join(h.why.split())[:LONGEST].rstrip() for h in kept if h.at == at]
        for why in dict.fromkeys(whys or [UNKEPT]):
            said.setdefault(why, []).append(when)
    return "; ".join(f"called {' and '.join(whens)}: {why}" for why, whens in said.items())


def lost(root: Path, record: Record) -> str:
    """WHY A DAY DID NOT COUNT (RB-572), each cause with the record's own detail; then the days
    lost since SINCE, each under its first cause, a book's with its lines. "" if it counts. A
    profit withheld for want of a price or a rate is its own cause, never a broker difference."""
    if record.counts:
        return ""
    unpriced = [name for name in record.mismatches if name.endswith(UNPRICED)]
    detail = {
        BOOK: f"{BOOK} on {', '.join(differ(record))}",
        PRICE: f"{PRICE} ({', '.join(unpriced)})",
        HALT: f"{HALT}, {_halts(root, record)}",
        CUT_OFF: f"{record.stopped} of {CUT_OFF} by a halt or the kill switch",
    }
    why = "; ".join(detail.get(cause, cause) for cause in _causes(record))
    kept = [r for r in records(root) if r.day >= SINCE]
    first = Counter(_causes(r)[0] for r in kept if not r.counts)
    lines = Counter(name for r in kept for name in differ(r))
    named = ", ".join(f"{s} {n}" for s, n in sorted(lines.items(), key=lambda x: (-x[1], x[0])))
    order = (BOOK, PRICE, HALT, UNSENT, CUT_OFF, UNNAMED)
    each = "; ".join(f"{first[c]} {c}" + f" ({named})" * (c is BOOK) for c in order if first[c])
    tally = f"\n📊 Lost since {SINCE.day} {SINCE:%b}: {first.total()} of {len(kept)} days: {each}"
    return f"❌ Why {record.day:%a %d %b} did not count: {why}" + tally * bool(first)
