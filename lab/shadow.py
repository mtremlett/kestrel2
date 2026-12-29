"""shadow - TWENTY STRATEGIES, EACH KEEPING A PRETEND ACCOUNT OF ITS OWN (his 13 Dec, STR-05).

After each close every one of the twenty decides on the bars stored, for every line it is
given, and fills at the next open in its own account of £5,000, every cost of `orders.charges`
taken on both legs, one equal slot a line. A pure function of the bars: a later day added gives
the same earlier days. It imports no broker, book or paper door; the desk's own book is never read.

An account enters only on a rule's fresh BUY on or after its first day, valued at each close
net of the sale that would close it. THE BOARD IS NOT JUDGED (`SAYS`, on every row)."""

from __future__ import annotations

import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, time
from decimal import Decimal, localcontext
from pathlib import Path

from desk import bars as store
from desk import intraday, keeper, strategy, venues
from desk.lines import LINES, YARDSTICK, Line
from desk.orders import Leg, charges
from desk.store import Bar
from desk.strategy import ARITHMETIC, Action, Rule
from lab import rulebook, weather

ACCOUNT = Decimal(5000)  #: each strategy's account, in pounds
SAYS = "not judged, a record from its first day only, never evidence for the ladder or for size"
#: The desk's sixteen daily paper rules (the zoo's, less its ten Grimes rules), then four more.
SIXTEEN = (
    "zoo_bollinger_squeeze", "zoo_breakout_20_10", "zoo_clenow_momentum", "zoo_connors_rsi2",
    "zoo_connors_three_day_high_low", "zoo_darvas_box", "zoo_donchian_channel_breakout",
    "zoo_donchian_fade_chop", "zoo_dual_momentum", "zoo_ema_9_21", "zoo_faber_tactical",
    "zoo_keltner_channel_trend", "zoo_raschke_swing", "zoo_supertrend_10_3",
    "zoo_trend_50_200", "zoo_williams_r",
)  # fmt: skip
FOUR = ("connors_double_7", "weekly_reversal_jegadeesh", "weinstein_stage", "minervini_breakout")
FIRST_DAY = date(2026, 12, 14)  #: his first Monday: no account holds a day before it
TOLD_FROM = time(22)  #: UK: New York has closed and the keeper has stored its bars
SEND = "SEND: "  #: opens the words the runner posts to his phone, as the data monitor's do
TOLD = "shadow_told_"  #: in the records, followed by a day: its board was marked to send
NO_ORDER = "None of the fifty is judged and no order was placed."
_ROOM = Decimal("1.005")  #: the first guess at shares, over the price: the costs come to less


def twenty() -> dict[str, Callable[[], Rule]]:
    """The twenty, by name, each a maker of a fresh rule."""
    return {
        **{n: intraday.ZOO_DAILY[n] for n in SIXTEEN},
        **{n: rulebook.rule(n) for n in FOUR},
    }


def fifty() -> tuple[str, ...]:
    """The twenty, then thirty more daily rules of the book in name order: no variant, and none
    the twenty already hold (itself or as its `zoo_` copy). The same list on every call."""
    held = set(twenty())
    more = sorted(
        n for n in rulebook.daily() if "[" not in n and n not in held and f"zoo_{n}" not in held
    )
    return (*twenty(), *more[:30])


def five(day: date) -> tuple[str, ...]:
    """The five of the fifty on one-share paper orders in `day`'s week, ten weeks a turn. A
    machinery test only, never evidence for the ladder. A day before `FIRST_DAY` is refused."""
    if day < FIRST_DAY:
        raise ValueError(f"no five on {day}: the first week starts {FIRST_DAY}")
    start = (day - FIRST_DAY).days // 7 % 10 * 5
    return fifty()[start : start + 5]


def fifty_rules() -> dict[str, Callable[[], Rule]]:
    """The fifty, by name, each a maker of a fresh rule."""
    made = twenty()
    return {n: made[n] if n in made else rulebook.rule(n) for n in fifty()}


@dataclass(frozen=True)
class Row:
    """One strategy's line of the board; `equity` is its account's value at each day's close."""

    name: str
    gain: Decimal  #: pounds after every cost, open holdings valued net of their sale
    trades: int  #: shares bought, in times
    worst_fall: Decimal  #: pounds, the deepest fall from a high of the account
    first_day: date
    equity: tuple[tuple[date, Decimal], ...]
    rising: Decimal | None = None  #: pounds made on days after the fund closed over its average
    falling: Decimal | None = None  #: pounds made on days after it closed at or under it


def _rate(line: Line, fx: Mapping[str, Mapping[date, Decimal]]) -> Callable[[date], Decimal]:
    """Pounds per unit of the line's currency on a day, the day's own: a later day never moves an
    earlier one. A day with no rate is refused by name."""
    if line.currency == "GBP":
        return lambda _: Decimal(1)
    rates = fx.get(line.currency, {})

    def on(day: date) -> Decimal:
        if day not in rates:
            raise ValueError(f"{line.symbol}: no rate of pounds to {line.currency} on {day}")
        return rates[day]

    return on


def _paid(line: Line, shares: int, price: Decimal, fx: Decimal) -> Decimal:
    """Pounds a purchase takes: the shares and every cost of the leg."""
    return shares * price * fx + charges(line, Leg.BUY, shares, price, fx).total


def _shares(line: Line, price: Decimal, fx: Decimal, cash: Decimal) -> int:
    """The most whole shares the cash buys, costs in."""
    shares = int(cash / (price * fx * _ROOM))
    while shares and _paid(line, shares, price, fx) > cash:
        shares -= 1
    return shares


def _line(
    make: Callable[[], Rule],
    line: Line,
    bars: Sequence[Bar],
    since: date,
    slot: Decimal,
    fx: Callable[[date], Decimal],
) -> tuple[dict[date, Decimal], int]:
    """One line's slot: its value at each close from `since`, and the times it bought."""
    rule, marks, cash, held, buys = make(), {}, slot, 0, 0
    decided = list(strategy._run("shadow", rule, line.symbol, bars))
    for n, bar in enumerate(bars):
        if bar.day < since:
            continue
        rate = fx(bar.day)
        if n and bars[n - 1].day >= since:
            act = decided[n - 1].action
            if act is Action.BUY and not held:
                held = _shares(line, bar.open, rate, cash)
                cash -= _paid(line, held, bar.open, rate) if held else 0
                buys += bool(held)
            elif act is Action.SELL and held:
                cash += held * bar.open * rate - charges(line, Leg.SALE, held, bar.open, rate).total
                held = 0
        sale = charges(line, Leg.SALE, held, bar.close, rate).total if held else 0
        marks[bar.day] = cash + held * bar.close * rate - sale
    return marks, buys


def _combined(
    per_line: Sequence[dict[date, Decimal]], slot: Decimal
) -> tuple[tuple[date, Decimal], ...]:
    """The lines' slots added up each day a line has a bar, a line without one at its last value."""
    last, out = [slot] * len(per_line), []
    for day in sorted(set().union(*per_line)):
        last = [m.get(day, v) for m, v in zip(per_line, last, strict=True)]
        out.append((day, sum(last, Decimal(0))))
    return tuple(out)


def _fall(equity: Sequence[tuple[date, Decimal]]) -> Decimal:
    peak = fall = Decimal(0)
    for _, value in equity:
        peak = max(peak, value)
        fall = max(fall, peak - value)
    return fall


def _weather(
    equity: Sequence[tuple[date, Decimal]], labels: Mapping[date, str]
) -> tuple[Decimal, Decimal] | None:
    """The account's change split by the fund's label at the close before each day, the first
    day's from the account's start; None where any day has no `up` or `down` label before it."""
    made, before = {weather.UP: Decimal(0), weather.DOWN: Decimal(0)}, ACCOUNT
    for day, value in equity:
        label = weather.decided(labels, day)
        if label not in made:
            return None
        made[label] += value - before
        before = value
    return made[weather.UP], made[weather.DOWN]


def board(
    bars: Mapping[Line, Sequence[Bar]],
    since: date,
    fx: Mapping[str, Mapping[date, Decimal]],
    rules: Mapping[str, Callable[[], Rule]] | None = None,
) -> tuple[Row, ...]:
    """Every strategy's row, by name: each decides on the bars up to a close and fills at the next
    open, from `since`'s close. fx: each foreign currency's pounds per unit, by day."""
    if not bars or not any(b.day >= since for series in bars.values() for b in series):
        raise ValueError(f"no line has a bar on or after {since}")
    slot, rows = ACCOUNT / len(bars), []
    fund = bars.get(YARDSTICK)
    labels = weather.trend(fund) if fund else {}
    with localcontext(ARITHMETIC):
        for name, make in sorted((rules or twenty()).items()):
            parts = [_line(make, ln, bs, since, slot, _rate(ln, fx)) for ln, bs in bars.items()]
            equity = _combined([m for m, _ in parts], slot)
            split = _weather(equity, labels) or (None, None)
            rows.append(
                Row(name, equity[-1][1] - ACCOUNT, sum(b for _, b in parts), _fall(equity),
                    equity[0][0], equity, *split)
            )  # fmt: skip
    return tuple(rows)


def _told(row: Row) -> str:
    if row.rising is None or row.falling is None:
        return ""
    return f", rising market £{row.rising:.2f}, falling market £{row.falling:.2f}"


def render(rows: Sequence[Row]) -> str:
    """The board in words, the best gain first; every row says it is not judged."""
    return "\n".join(
        f"{r.name}: gain £{r.gain:.2f} after costs, {r.trades} trades, worst fall "
        f"£{r.worst_fall:.2f}, first day {r.first_day}{_told(r)} - {SAYS}"
        for r in sorted(rows, key=lambda r: (-r.gain, r.name))
    )


def _held(
    home: Path, day: date
) -> tuple[dict[Line, tuple[Bar, ...]], dict[str, dict[date, Decimal]], list[str]]:
    """The stored daily bars of every line the desk trades, read only, and the pound's own rate
    on each foreign day since the first. A line due a bar on `day` and without it, or a foreign
    day without a rate, is named and left out; the rest go on."""
    path, named = home / store.LIVE, list[str]()
    held: dict[Line, tuple[Bar, ...]] = {}
    rates: dict[str, dict[date, Decimal]] = {}
    for line in LINES:
        got = store.daily(path, line)
        due = bool(venues.sessions(line.venue, day, day))
        if due and not any(b.day == day for b in got):
            named.append(f"{line.symbol}: no bar for {day}")
            continue
        days = {b.day for b in got if b.day >= FIRST_DAY}
        if line.currency != "GBP":
            try:
                rates.setdefault(line.currency, {}).update({d: keeper.pound(home, d) for d in days})
            except keeper.Stale as e:
                named.append(f"{line.symbol}: {e}")
                continue
        held[line] = got
    return held, rates, named


def run(records: Path, home: Path, now: datetime) -> str:
    """Today's board of the fifty accounts from `FIRST_DAY`, printed marked `SEND: ` the first time
    it is asked for that day, for the runner to send; a second asking gives it unmarked. Before
    `TOLD_FROM`, before the first day or on a day no venue trades, a plain line with no mark. A line
    without its bar is named. Reads the store only: no order, book, broker or phone line."""
    uk = venues.uk_time(now)
    day = uk.date()
    if uk.time() < TOLD_FROM:
        return f"shadow: {day} is told from {TOLD_FROM:%H:%M} UK, once the closes are stored"
    if day < FIRST_DAY or not any(venues.sessions(ln.venue, day, day) for ln in LINES):
        return f"shadow: no accounts are kept for {day}"
    held, rates, named = _held(home, day)
    said = [f"The fifty accounts, {day}:", render(board(held, FIRST_DAY, rates, fifty_rules()))]
    from lab import shadow_supertrend  # the module imports this one, so only here

    st_rows, st_named = shadow_supertrend.stored(home, now, day)
    said += [render(st_rows)] if st_rows else []
    said += [f"Left out, {n}" for n in (*named, *st_named)] + [NO_ORDER]
    words, told = chr(10).join(said), records / f"{TOLD}{day}"
    if told.exists():
        return words
    records.mkdir(parents=True, exist_ok=True)
    told.touch()
    return SEND + words


def main(argv: Sequence[str]) -> int:
    """`python -m lab.shadow <records> <data home>`: today's board, printed, marked once a day."""
    if len(argv) != 2:
        sys.exit("usage: python -m lab.shadow <records> <data home>")
    records, home = map(Path, argv)
    sys.stdout.write(run(records, home, datetime.now(UTC)) + chr(10))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
