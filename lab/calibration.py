"""calibration - EACH RUNG'S PASS RATE ON NOISE, as the deep run's "Calibration:" line (R-MONEY-43).

    python -m lab.calibration [worlds]

A noise world is a rule with no edge on a line of its own: a seeded walk of bars that moves
every day, with volume far above any leg, and WORLD_TRADES trades priced at its closes whose
gains after costs are normal about nothing (the walk rises by the cost while one is held and
falls by it between, so the line is driftless), seeded, so a night's line is repeatable. Every
rung that reads the bars reads that world's own (never one flat fixture: pattern 10).
The first rung and every rung the package declares (`rung.found`) judge each world, and the
line tells how many passed. A rung that passes noise far above its stated rate is broken:
the first rung outside the exact band of its stated rate (`STATED`, `rung.noise_band`) is
marked OUT with that band and the command exits 1 (pattern 10). The line is the
desk's `desk.simcity` deep run's Calibration, which the desk may not compute."""

from __future__ import annotations

import random
import sys
from collections.abc import Sequence
from datetime import date, timedelta
from decimal import Decimal

from desk.lines import LINES
from desk.orders import Charges
from desk.store import Bar
from lab import cell, luck, rung
from lab.cell import Cell, Trade
from lab.rung import Priced, Verdict

WORLDS, WORLD_TRADES = 500, 120
SPREAD, COST = 0.02, Decimal("0.004")  #: a trade's gain deviation, and the cost each pays
PAID, ZERO, START = Decimal(1000), Decimal(0), date(2010, 1, 4)
CENT, VOLUME = Decimal("0.0001"), 10**9  #: a price's grain; a day's volume, no leg near 1% of it
VUSA = next(x for x in LINES if x.symbol == "VUSA")
OUT = "OUT of its band"
#: The most a no-edge cell passes the first rung at, fixed from the rung as built when this loads:
#: a rung altered afterwards (a bar lowered, a minimum dropped) falls out of its band.
STATED = luck.tail(float(rung.T_PASS), rung.MIN_TRADES - 1)
DAYS = 6 * WORLD_TRADES + 3  #: a trade each six days, held three: over the 600 the bootstrap draws


def bars(rng: random.Random) -> tuple[Bar, ...]:
    """A world's line: a walk whose three days a trade holds rise by the cost and whose three
    between fall by it, each day's move normal about that with SPREAD over three days."""
    price, out = PAID, []
    for n in range(DAYS):
        tilt = COST / 3 if n % 6 in (1, 2, 3) else -COST / 3
        step = tilt + Decimal(str(round(rng.gauss(0, SPREAD / 3**0.5), 6)))
        price = (price * (1 + step) if n else price).quantize(CENT)
        out.append(Bar(START + timedelta(days=n), price, price, price, price, VOLUME))
    return tuple(out)


def world(seed: int) -> tuple[Verdict, tuple[Bar, ...]]:
    """The first rung's verdict on one seeded rule of noise, and the line it was priced on."""
    line = bars(random.Random(seed))  # noqa: S311 - a repeatable draw, not a secret
    key = cell.key(Cell("breakout_20_10", VUSA, START, line[-1].day), line)
    trades = []
    for n in range(WORLD_TRADES):
        buy, sell = line[6 * n], line[6 * n + 3]
        trades.append(
            Priced(
                Trade(buy.day, sell.day),
                1,
                buy.close,
                sell.close,
                Charges(COST * buy.close, ZERO, ZERO, ZERO, ZERO),
                (buy.day, sell.day),
                None,
            )
        )
    return rung.verdict(key, tuple(trades)), line


def passes(worlds: int) -> dict[str, int]:
    """How many of the worlds each rung passes, the first rung and the declared ones."""
    declared, _ = rung.found()
    count = {"first": 0, **{one.name: 0 for one in declared}}
    for seed in range(worlds):
        first, line = world(seed)
        count["first"] += first.passed
        for one in declared:
            count[one.name] += one.judge(first, line, {})[0] is rung.Answer.PASS
    return count


def words(worlds: int) -> str:
    """The deep run's line: each rung's passes among the worlds, as a share, the first rung
    marked OUT with its band when its count lies outside it."""
    count = passes(worlds)
    low, high = rung.noise_band(worlds, STATED)
    mark = {"first": "" if low <= count["first"] <= high else f" {OUT} {low}-{high}"}
    shares = ", ".join(f"{name} {n / worlds:.1%}{mark.get(name, '')}" for name, n in count.items())
    return f"Calibration: {shares} passed of {worlds} noise worlds of {WORLD_TRADES} trades"


def main(argv: Sequence[str]) -> int:
    """Print the line; the one optional argument is the number of worlds. 1 when a rung is OUT."""
    if len(argv) > 1 or (argv and not argv[0].isdigit()):
        sys.exit("usage: python -m lab.calibration [worlds]")
    line = words(int(argv[0]) if argv else WORLDS)
    sys.stdout.write(line + "\n")
    return int(OUT in line)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
