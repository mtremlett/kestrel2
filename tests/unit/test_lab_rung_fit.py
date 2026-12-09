"""The fit rung: a rule cloned from one already running on paper FAILS, one that shares part of
its days is WEAK, an unrelated one passes; the rules set beside it are the desk's five, never
the zoo."""

from __future__ import annotations

import random
from collections.abc import Sequence
from dataclasses import replace
from decimal import Decimal

import pytest
from test_lab_rung import VUSA, _walk

from desk.orders import Charges
from desk.strategy import STRATEGIES
from lab import cell, rung, rung_fit
from lab.cell import Cell, Record, Trade
from lab.rung import Answer, Priced

BARS = _walk(3, 0.0, days=8000)
RECORD = cell.run(Cell("breakout_20_10", VUSA, BARS[0].day, BARS[-1].day), BARS)
SOLD = [t for t in RECORD.trades if t.sold is not None]
Copy = type("Copy", (STRATEGIES["breakout_20_10"],), {})  #: a clone, under another name


def _first(record: Record, trades: Sequence[Trade], mean: float = 0.02) -> rung.Verdict:
    """The first rung's verdict on these of the record's trades, each planted a gain about mean."""
    rng, paid = random.Random(1), Decimal(1000)  # noqa: S311 - a repeatable test sample
    costs = Charges(Decimal(1), *[Decimal(0)] * 4)
    return rung.verdict(
        record.key,
        tuple(
            Priced(
                t,
                1,
                paid,
                paid * (1 + Decimal(f"{rng.gauss(mean, 0.01):.6f}")),
                costs,
                (t.bought, t.sold or t.bought),
                None,
            )
            for t in trades
        ),
    )


def _thirds(kept: int) -> list[Trade]:
    """Of every three of the rule's trades, the first `kept`: its days a part of the clone's."""
    return [t for n, t in enumerate(SOLD) if n % 3 < kept]


@pytest.mark.parametrize(
    ("kept", "answer", "says"),
    [
        (3, Answer.FAIL, "FAIL: moves 1.00 with copy"),
        (2, Answer.DOUBT, "WEAK: moves 0.80"),
        (1, Answer.PASS, "new: moves 0.56"),
    ],
)
def test_a_clone_fails_a_part_of_one_is_weak_and_a_small_part_passes(
    monkeypatch: pytest.MonkeyPatch, kept: int, answer: Answer, says: str
) -> None:
    """Its days a subset of the clone's, the correlation is about the root of the share kept."""
    monkeypatch.setattr(rung_fit, "RUNNING", {"copy": Copy})
    first = _first(RECORD, _thirds(kept))
    assert first.answer is Answer.PASS
    got, why = rung_fit.RUNG.judge(first, BARS, {})
    assert got is answer and why.startswith(says), why


def test_the_rule_itself_running_on_paper_is_passed_over(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(rung_fit, "RUNNING", {"same": STRATEGIES["breakout_20_10"]})
    got, why = rung_fit.RUNG.judge(_first(RECORD, SOLD), BARS, {})
    assert got is Answer.PASS and "no rule running on paper" in why, why


def test_a_variant_of_a_book_rule_is_not_set_beside_its_own_family(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A variant (the sweep's, the plateau's neighbours) is its book rule with one setting moved:
    set beside its own base it would FAIL where the published setting is skipped."""
    monkeypatch.setattr(rung_fit, "RUNNING", {"base": STRATEGIES["breakout_20_10"]})
    moved = cell.run(Cell("breakout_20_10[entry=15]", VUSA, BARS[0].day, BARS[-1].day), BARS)
    got, why = rung_fit.RUNG.judge(_first(moved, [t for t in moved.trades if t.sold]), BARS, {})
    assert got is Answer.PASS and "no rule running on paper" in why, why


def test_a_line_that_never_moved_on_its_held_days_is_thin_never_a_fault_or_a_nan() -> None:
    """Flat closes give no day-to-day swing to set beside any rule: too little to judge."""
    flat = [replace(bar, close=BARS[0].close) for bar in BARS]
    record = cell.run(Cell("breakout_20_10", VUSA, flat[0].day, flat[-1].day), flat)
    first = _first(record, [t for t in RECORD.trades if t.sold])
    got, why = rung_fit.RUNG.judge(first, flat, {})
    assert got is Answer.THIN and "never moved" in why, why


def test_a_rule_the_first_rung_did_not_pass_keeps_its_answer() -> None:
    assert rung_fit.RUNG.judge(_first(RECORD, SOLD, -0.02), BARS, {})[0] is Answer.FAIL
    assert rung_fit.RUNG.judge(_first(RECORD, SOLD[:5]), BARS, {})[0] is Answer.THIN
    assert rung_fit.RUNG.judge(rung.verdict(RECORD.key, ()), BARS, {})[0] is Answer.FAULT


def test_the_running_rules_are_the_desks_five_and_never_the_zoos_machinery() -> None:
    assert dict(rung_fit.RUNNING) == dict(STRATEGIES)
    assert rung_fit.RUNG in rung.found()[0] and rung_fit.RUNG.name == "fit"


def test_a_clone_whose_last_trade_is_still_held_moves_1_00_with_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """MARKED OPEN (his 29 Nov): the first rung judges a trade still held at the window's end, so
    its held days are the cell's days too, and a clone moves with it exactly."""
    monkeypatch.setattr(rung_fit, "RUNNING", {"copy": Copy})
    cut = BARS[: next(n for n, bar in enumerate(BARS) if bar.day == SOLD[-1].sold)]
    record = cell.run(Cell("breakout_20_10", VUSA, cut[0].day, cut[-1].day), cut)
    assert record.trades[-1].sold is None
    fit = rung_fit.judge(_first(record, record.trades), cut)
    assert fit.answer is Answer.FAIL and fit.correlation == pytest.approx(1.0, abs=1e-9), fit


def test_the_fit_memo_holds_no_more_than_its_bound_however_many_lines(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A worker fits line after line: the running rules' days are kept for the line in hand
    only, never for every line it was shown (pattern 26)."""
    monkeypatch.setattr(rung_fit, "RUNNING", {"copy": Copy})
    monkeypatch.setattr(rung_fit, "_HELD", {})
    for n in range(100):
        bars = BARS[: 3000 + n]  #: each a line of its own: its own bars, its own hash
        record = cell.run(Cell("breakout_20_10", VUSA, bars[0].day, bars[-1].day), bars)
        fit = rung_fit.judge(_first(record, [t for t in record.trades if t.sold]), bars)
        assert fit.answer is Answer.FAIL, (n, fit)
        assert n + 1 not in (10, 100) or len(rung_fit._HELD) <= len(rung_fit.RUNNING), n
