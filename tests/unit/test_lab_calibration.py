"""Each rung's pass rate on seeded worlds of noise: a rule with no edge on a walk of its own, priced
at its closes, whose gains after costs are normal about nothing (R-MONEY-43). And the first rung
proven alone: a planted edge passes, five hundred cells of pure noise pass at the stated rate
and no more, a power curve rises, a broken rung is caught, and the old desk's audit defects
(LAD-09, LAD-03, LAD-08) stay cases that must fail."""

from __future__ import annotations

import random
from datetime import date, timedelta
from decimal import Decimal

import pytest
from test_lab_rung import FREE

from desk.lines import LINES
from desk.orders import Charges
from desk.store import Bar
from lab import cell, luck, rung, rung_ci
from lab.cell import Cell, Key, Trade
from lab.rung import Answer, Priced, Verdict, noise_band

VUSA = next(line for line in LINES if line.symbol == "VUSA")
DAY, CELLS = date(2020, 1, 1), 500
WORLD_TRADES = 120
SPREAD, COST = 0.02, Decimal("0.004")  #: a trade's gain deviation, and the cost each pays
PAID, ZERO, START = Decimal(1000), Decimal(0), date(2010, 1, 4)
CENT, VOLUME = Decimal("0.0001"), 10**9  #: a price's grain; a day's volume, no leg near 1% of it
#: The most a no-edge cell passes the first rung at, fixed from the rung as built when this loads:
#: a rung altered afterwards (a bar lowered, a minimum dropped) falls out of its band.
STATED = luck.tail(float(rung.T_PASS), rung.MIN_TRADES - 1)
DAYS = 6 * WORLD_TRADES + 3  #: a trade each six days, held three: over the 600 the bootstrap draws


def _bars(rng: random.Random) -> tuple[Bar, ...]:
    """A world's line: a walk whose three days a trade holds rise by the cost and whose three
    between fall by it, each day's move normal about that with SPREAD over three days."""
    price, out = PAID, []
    for n in range(DAYS):
        tilt = COST / 3 if n % 6 in (1, 2, 3) else -COST / 3
        step = tilt + Decimal(str(round(rng.gauss(0, SPREAD / 3**0.5), 6)))
        price = (price * (1 + step) if n else price).quantize(CENT)
        out.append(Bar(START + timedelta(days=n), price, price, price, price, VOLUME))
    return tuple(out)


def _world(seed: int) -> tuple[Verdict, tuple[Bar, ...]]:
    """The first rung's verdict on one seeded rule of noise, and the line it was priced on."""
    line = _bars(random.Random(seed))  # noqa: S311 - a repeatable draw, not a secret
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


def _passes(worlds: int) -> dict[str, int]:
    """How many of the worlds each rung passes, the first rung and the declared ones."""
    declared, _ = rung.found()
    count = {"first": 0, **{one.name: 0 for one in declared}}
    for seed in range(worlds):
        first, line = _world(seed)
        count["first"] += first.passed
        for one in declared:
            count[one.name] += one.judge(first, line, {})[0] is Answer.PASS
    return count


def _cell(seed: int, edge: float, trades: int = rung.MIN_TRADES) -> Verdict:
    """One cell of so many trades, each gain drawn around the edge with a spread of 2%."""
    rng = random.Random(seed)  # noqa: S311 - a repeatable test draw, not a secret
    back = [Decimal(f"{100 * (1 + rng.gauss(edge, 0.02)):.4f}") for _ in range(trades)]
    priced = tuple(
        Priced(Trade(DAY, DAY), 1, Decimal(100), b, FREE, (DAY, DAY), None) for b in back
    )
    return rung.verdict(Key(Cell("breakout_20_10", VUSA, DAY, DAY), "code", str(seed)), priced)


def _noise() -> list[Verdict]:
    return [_cell(seed, 0) for seed in range(CELLS)]


def test_the_stated_rate_is_students_published_one() -> None:
    #: the textbook's 2.5% beyond 2.0452 at 29 degrees of freedom: 2.0 is a little nearer
    assert 0.025 < STATED < 0.03
    assert pytest.approx(0.0274, abs=0.0001) == STATED
    #: Feller's exact binomial: ten fair-coin flips, 0.002 missed, hold 0 to 10 and 1 to 9
    assert noise_band(10, 0.5, 0.002) == (1, 9)
    assert noise_band(10, 0.5, 0.0005) == (0, 10)
    for wrong in ((0, 0.5, 0.1), (10, 0.0, 0.1), (10, 0.5, 1.0)):
        with pytest.raises(ValueError, match="out of range"):
            noise_band(*wrong)


def test_a_planted_edge_passes() -> None:
    assert all(_cell(seed, 0.02).passed for seed in range(CELLS))


def test_pure_noise_passes_at_about_the_stated_rate_and_no_more() -> None:
    passes = sum(v.passed for v in _noise())
    low, high = noise_band(CELLS, STATED)
    assert low <= passes <= high, f"{passes} of {CELLS}, band {low}-{high}, stated {STATED}"
    assert passes > 0, "a rung that never passes noise has a bar that nothing could clear"


def test_the_power_curve_rises_with_the_edge() -> None:
    power = [
        sum(_cell(s, e, 40).passed for s in range(CELLS)) / CELLS for e in (0.004, 0.008, 0.016)
    ]
    assert power[0] < 0.4 < 0.6 < power[1] < 0.95 < power[2] == 1.0, power


@pytest.mark.parametrize("damage", [("T_PASS", Decimal(1)), ("MIN_TRADES", 5)])
def test_a_broken_copy_of_the_rung_is_caught(
    monkeypatch: pytest.MonkeyPatch, damage: tuple[str, object]
) -> None:
    monkeypatch.setattr(rung, *damage)
    noise = [_cell(seed, 0, 30 if damage[0] == "T_PASS" else 5) for seed in range(CELLS)]
    low, high = noise_band(CELLS, STATED)
    assert (
        sum(v.passed for v in noise) > high
    ), "a bar lowered or a minimum dropped passes more noise"


def test_the_old_audits_defects_stay_failing_cases() -> None:
    #: LAD-09: a strong run of too few trades is not enough evidence, and not a pass
    strong = _cell(1, 0.02, rung.MIN_TRADES - 1)
    assert strong.t is not None and strong.t > 5 and strong.answer is Answer.THIN
    #: LAD-03, LAD-08: of five hundred noise cells about fourteen pass alone, and none is
    #: believed once each is corrected for the whole set at the one 5%
    noise = _noise()
    assert sum(v.passed for v in noise) > 0
    assert not any(c.passed for c in luck.correct(noise, 0))


def test_noise_passes_every_rung_at_about_its_stated_rate() -> None:
    worlds = 200
    count = _passes(worlds)
    declared, _ = rung.found()
    assert list(count) == ["first", *(one.name for one in declared)]
    low, high = noise_band(worlds, STATED)
    assert low <= count["first"] <= high, "the first rung lands in its stated band"
    assert all(n <= 0.10 * worlds for n in count.values()), count


def test_a_noise_world_is_long_enough_for_the_bootstrap_to_draw() -> None:
    """R-RUNNER-503: the calibration's ci answer is the bootstrap's too, never its THIN."""
    drawn = rung_ci.bootstrap(*_world(0), {})
    assert drawn.answer is not Answer.THIN


def test_every_rung_reading_the_bars_judges_noise_worlds_on_bars_that_move() -> None:
    """Pattern 10: a rung judged on flat bars answers the fixture (liquidity FAIL on a volume of
    1), so its 10%-or-under could never fail. Each world prices on its own walk."""
    declared, _ = rung.found()
    worlds = [_world(seed) for seed in range(60)]
    assert worlds[0][1] != worlds[1][1], "each world's bars are its own"
    passed = [(first, bars) for first, bars in worlds if first.passed]
    assert passed, "noise passes the first rung at its stated rate, so some worlds to read"
    for first, bars in passed:
        assert len({bar.close for bar in bars}) > len(bars) / 2, "a walk, never a flat line"
        day = {bar.day: bar for bar in bars}
        for p in first.trades:  #: each trade's prices are its bars', never drawn beside them
            assert (p.paid, p.received) == (day[p.held[0]].close, day[p.held[1]].close)
        said = {one.name: one.judge(first, bars, {})[0] for one in declared}
        assert said["liquidity"] is Answer.PASS, said
