"""The confidence-interval rung (rung 3), proven alone: a known answer from the literature, a
planted edge, pure noise at the stated rate, a power curve, broken copies, and the old audit's
defects (LAD-09, LAD-03, LAD-08) kept as cases that must fail."""

from __future__ import annotations

import math
import random
from collections.abc import Callable, Sequence
from datetime import date
from decimal import Decimal

import pytest
from test_lab_calibration import _cell as _first
from test_lab_rung import AAPL, FREE

from lab import rung, rung_ci
from lab.cell import Cell, Key, Trade
from lab.rung import MIN_TRADES, Answer, Priced

Judge = Callable[[Sequence[Decimal]], Answer]
CELLS, TRADES = 500, 200
#: the chance a mean sits two standard errors above nothing by luck alone: 1 - Phi(2)
STATED = 1 - 0.5 * (1 + math.erf(2 / math.sqrt(2)))


def _cell(rng: random.Random, edge: float, n: int = TRADES) -> list[Decimal]:
    """n trade gains of unit spread whose true mean is `edge` spreads."""
    return [Decimal(str(round(rng.gauss(edge, 1), 6))) for _ in range(n)]


def _binomial_range(n: int, p: float, tail: float = 0.001) -> tuple[int, int]:
    """The counts out of n that a rate p gives all but `tail` of the time on either side."""
    cdf, low, high = 0.0, 0, n
    for k in range(n + 1):
        cdf += math.comb(n, k) * p**k * (1 - p) ** (n - k)
        if cdf < tail:
            low = k + 1
        if cdf >= 1 - tail:
            high = k
            break
    return low, high


def _passes(judge: Judge, edge: float, seed: int) -> int:
    """How many of CELLS cells with this true edge the rung passes."""
    rng = random.Random(seed)  # noqa: S311 - a repeatable test draw, not a secret
    return sum(judge(_cell(rng, edge)) is Answer.PASS for _ in range(CELLS))


def _sound(judge: Judge) -> bool:
    """A rung is sound if it passes a planted edge and passes noise at about the stated rate."""
    low, high = _binomial_range(CELLS, STATED)
    return _passes(judge, 0.5, 1) > 0.95 * CELLS and low <= _passes(judge, 0.0, 2) <= high


def test_known_answer_from_the_textbook() -> None:
    """Wasserman, All of Statistics, section 6.3.2: the mean plus and minus z times s over root n.
    Gains 1..5: mean 3, s squared 2.5, standard error sqrt(0.5); two errors give 1.5858, 4.4142."""
    _, low, high = rung.interval([Decimal(g) for g in range(1, 6)])
    assert (round(low, 4), round(high, 4)) == (Decimal("1.5858"), Decimal("4.4142"))


def test_a_planted_edge_passes_and_noise_passes_at_the_stated_rate_only() -> None:
    assert _sound(rung_ci.judge)


def test_power_at_three_effect_sizes() -> None:
    """With 200 trades an edge of 0.1 spreads is rarely found, 0.2 half the time, 0.4 always."""
    small, mid, large = (_passes(rung_ci.judge, e, 3) / CELLS for e in (0.1, 0.2, 0.4))
    assert small < 0.45 < 0.5 < mid < 0.95 < large
    assert large > 0.99


def test_a_broken_copy_is_caught() -> None:
    """Two plausible mistakes fail the same proof: forgetting the root of n, and a sign test."""

    def no_root_n(gains: Sequence[Decimal]) -> Answer:
        mean = sum(gains, Decimal(0)) / len(gains)
        sd = (sum(((g - mean) ** 2 for g in gains), Decimal(0)) / (len(gains) - 1)).sqrt()
        return Answer.PASS if mean - 2 * sd > 0 else Answer.DOUBT

    def sign_only(gains: Sequence[Decimal]) -> Answer:
        return Answer.PASS if sum(gains, Decimal(0)) > 0 else Answer.DOUBT

    assert not _sound(no_root_n)
    assert not _sound(sign_only)


def test_the_old_audits_defects_must_fail() -> None:
    wins = [Decimal(1) + Decimal(n) / 100 for n in range(MIN_TRADES - 1)]
    assert rung_ci.judge(wins) is Answer.THIN  # LAD-09: too few trades is thin, never a pass
    assert rung_ci.judge([]) is Answer.FAULT  # LAD-09: no trade at all says nothing of the rule
    with pytest.raises(ValueError, match="no spread"):
        rung_ci.judge([Decimal(1)] * MIN_TRADES)  # LAD-09: gains with no spread are refused
    rare_loss = [Decimal("0.01")] * 59 + [Decimal(-1)]
    assert rung_ci.judge(rare_loss) is Answer.DOUBT  # LAD-03: one large loss widens the interval
    assert rung_ci.judge([-g for g in wins * 2]) is Answer.FAIL  # LAD-08: a loss is a fail
    # LAD-08: an interval holding nothing is never a pass or a fail
    assert rung_ci.judge([Decimal(g % 3 - 1) for g in range(90)]) is Answer.DOUBT


def test_the_bootstrap_is_on_the_judges_path(monkeypatch: pytest.MonkeyPatch) -> None:
    """R-RUNNER-503: `Rung.judge` is given the bars and the rates and calls the bootstrap; an
    interval's PASS stands unless the redrawn blocks FAIL (then DOUBT); a THIN says it skipped."""
    first, seen = _first(1, 0.02), []
    for answer, held in (
        (Answer.PASS, Answer.PASS),
        (Answer.THIN, Answer.PASS),
        (Answer.FAIL, Answer.DOUBT),
    ):

        def drawn(*given: object, answer: Answer = answer) -> rung_ci.Redrawn:
            seen.append(given)
            return rung_ci.Redrawn(599, 0.3, answer)

        monkeypatch.setattr(rung_ci, "bootstrap", drawn)
        given, words = rung_ci.RUNG.judge(first, [], {date(2020, 1, 1): Decimal(1)})
        assert given is held and (answer is Answer.THIN) == ("skipped: 599 days" in words), words
    assert seen == [(first, [], {date(2020, 1, 1): Decimal(1)})] * 3


def test_29_priced_trades_and_the_planted_stop_loss_are_thin_never_judged_as_30() -> None:
    """R-RUNGS-44: the loss planted at a stop (G2) is no trade; the rung counts trades, as the
    first rung's one rule does, so 29 winners are THIN however clear their interval."""
    day = date(2010, 1, 4)
    priced = tuple(
        Priced(Trade(day, day), 1, Decimal(100), Decimal(101 + n % 3), FREE, (day, day), Decimal(0))
        for n in range(MIN_TRADES - 1)
    )
    first = rung.verdict(Key(Cell("breakout_20_10", AAPL, day, day), "code", "AAPL"), priced)
    assert len(first.gains) == MIN_TRADES and first.answer is Answer.THIN  #: one planted
    answer, why = rung_ci.RUNG.read(first)
    assert answer is Answer.THIN and why.startswith(f"{MIN_TRADES - 1} trades"), why


def test_a_trade_must_clear_the_bills_rate_for_its_days_held() -> None:
    """R-MONEY-65: sixty trades each held a year, earning 3% to 5% after costs, are clear of nothing
    but each short of the bills' 6% a year: never PASS; at 1% a year the same trades pass. A
    month the bills line lacks is refused by name, never taken as nothing earned."""
    buy, sale = date(2001, 1, 1), date(2002, 1, 1)

    def trade(n: int, stop: Decimal | None) -> Priced:
        got = Decimal(103 + n % 3)
        return Priced(Trade(buy, sale), 1, Decimal(100), got, FREE, (buy, sale), stop)

    priced = tuple(trade(n, Decimal("-0.02") if n == 0 else None) for n in range(60))
    first = rung.verdict(Key(Cell("breakout_20_10", AAPL, buy, sale), "code", "AAPL"), priced)
    assert rung_ci.RUNG.read(first)[0] is Answer.PASS  #: clear of nothing
    months = {date(2001, m, 1): Decimal(6) for m in range(1, 13)}
    assert rung_ci.bills((buy, sale), months) == Decimal("0.06")
    edge = {date(2001, 1, 1): Decimal(365), date(2001, 2, 1): Decimal(730)}  #: 1% and 2% a day
    assert rung_ci.bills((date(2001, 1, 30), date(2001, 2, 2)), edge) == Decimal("0.04")
    answer, why = rung_ci.cleared(first, months)
    assert answer is Answer.FAIL and "beyond the bills" in why, why
    low = {month: Decimal(1) for month in months}
    assert rung_ci.cleared(first, low)[0] is Answer.PASS
    with pytest.raises(ValueError, match="no rate for December 2001"):
        rung_ci.cleared(first, {m: r for m, r in low.items() if m.month != 12})


def test_the_cash_hurdles_planted_stop_is_charged_the_bills_and_too_few_trades_are_thin() -> None:
    """R-RUNGS-67: a stop whose loss clears the bills only uncharged is not PASS through `cleared`;
    the same cell without its stop is PASS; 29 trades are THIN, never asking for a bills month."""
    buy, sale = date(2001, 1, 1), date(2002, 1, 1)
    months = {date(2001, m, 1): Decimal(1) for m in range(1, 13)}  #: 1% a year: 0.01 a trade

    def verdict(count: int, stop: str | None) -> rung.Verdict:
        priced = tuple(
            Priced(Trade(buy, sale), 1, Decimal(100), Decimal(103 + n % 3), FREE, (buy, sale),
                   Decimal(stop) if stop and n == 0 else None)
            for n in range(count)
        )  # fmt: skip
        return rung.verdict(Key(Cell("breakout_20_10", AAPL, buy, sale), "code", "AAPL"), priced)

    stopped = verdict(60, "-0.57")
    uncharged = (
        *(p.gain - rung_ci.bills(p.held, months) for p in stopped.trades),
        Decimal("-0.57"),
    )
    assert rung_ci.judge(uncharged) is Answer.PASS  #: the stop's own days of bills left out
    assert rung_ci.cleared(stopped, months)[0] is not Answer.PASS
    assert rung_ci.cleared(verdict(60, None), months)[0] is Answer.PASS
    answer, why = rung_ci.cleared(verdict(MIN_TRADES - 1, None), {})  #: no month: never asked
    assert answer is Answer.THIN and why.startswith(f"{MIN_TRADES - 1} trades"), why
