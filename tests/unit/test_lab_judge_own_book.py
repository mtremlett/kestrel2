"""Faults two readers found on 22 Dec 2026 in rungs that read a strategy other than by its one own
book, or on days that were none of its own: each with a planted case the old ladder let through."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date, timedelta

import numpy as np
import pytest
from numpy.typing import NDArray

from lab import (
    judge_board,
    judge_book,
    judge_final,
    judge_luck,
    judge_results,
    judge_rung_chance,
    judge_rung_luck,
    judge_rung_market,
    judge_rung_walk,
    judge_strategies,
)
from lab.judge_book import FULL, How
from lab.judge_final import Said, Verdict
from lab.judge_holdings import Holdings
from lab.judge_rung import BOOK_PENCE
from lab.worlds import YEAR

NAME, YEARS = "a planted rule", 20
DAYS = tuple(date(2000, 1, 3) + timedelta(n) for n in range(YEARS * YEAR))
Grid = NDArray[np.int64]


@pytest.fixture(autouse=True)
def _forgets() -> Iterator[None]:
    """No planted rule outlives its test."""
    yield
    judge_strategies.REGISTERED.clear()


def _closes(yearly: float, cash: float, seed: int = 0, funds: int = 1) -> Grid:
    """Funds that swing 16% a year and gain exactly `yearly` over the years, then a cash fund that
    earns its rate every day."""
    noise = np.random.default_rng(seed).normal(0, 0.01, (len(DAYS), funds))
    noise -= noise.mean(axis=0)
    rate = np.full((len(DAYS), 1), cash / YEAR)
    moves = np.column_stack([noise + yearly / YEAR, rate])
    out: Grid = np.rint(1_000_000 * np.exp(np.cumsum(moves, axis=0))).astype(np.int64)
    return out


def _asks(days: NDArray[np.bool_], closes: Grid, share: int = FULL * 9 // 10) -> Grid:
    """That share asked of the first fund on these days."""
    asked = np.zeros(closes.shape, dtype=np.int64)
    asked[days, 0] = share
    return asked


@pytest.mark.parametrize("how", ["closes", "opens", "a fixed sum"])
def test_the_walk_reads_the_years_after_the_fifth_of_the_one_own_book(how: str) -> None:
    """No year starts from cash with a buy never made, no fixed sum grows with the account, and cash
    is off it: the walk's days are the very days every other rung reads."""
    closes = _closes(0.12, 0.03)
    n = np.arange(len(DAYS))
    asked = _asks(n % 100 < 97 if how == "closes" else n % 40 < 25, closes)
    trades = {
        "closes": None,
        "opens": How(fills=np.rint(closes * 1.001).astype(np.int64)),
        "a fixed sum": How(fixed=True),
    }[how]
    judge_strategies.register(NAME, closes, asked, how=trades)
    h = Holdings(NAME, closes, DAYS)
    own = h.own_book()[0].returns[5 * YEAR :]
    assert judge_rung_walk.read(h, {"mark": 3.16})[0] == pytest.approx(judge_luck.stand(own))


@pytest.mark.parametrize(("yearly", "at"), [(0.12, 3.16), (0.10, 2.0)])
def test_a_rule_lifted_over_a_mark_by_the_cash_rate_alone_is_not_walked_through(
    yearly: float, at: float
) -> None:
    """In a fund that gains 12% or 10% a year while cash pays 6%: over nothing it stands past the
    mark for real money, or for paper; over cash it does not."""
    closes = _closes(yearly, 0.06)
    judge_strategies.register(NAME, closes, _asks(np.ones(len(DAYS), dtype=bool), closes))
    h, mark = Holdings(NAME, closes, DAYS), {"mark": at}
    raw = h.book(BOOK_PENCE, judge_book.Costs()).returns[5 * YEAR :]
    assert judge_luck.stand(raw) >= mark["mark"]
    assert not judge_rung_walk.holdings(h, mark)


def test_a_rule_whose_past_holdings_change_with_later_days_is_refused_by_the_walk(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    closes = np.repeat(_closes(0.1, 0.0), 5, axis=1)

    def peeks(seen: Grid) -> Grid:
        return _asks(np.full(len(seen), bool(seen[-1, 0] > seen[-2, 0])), seen)

    monkeypatch.setattr(judge_strategies, "THE_FOUR", {"trend blend": peeks})
    with pytest.raises(ValueError, match="trend blend: holdings by day .* on later days"):
        judge_rung_walk.read(Holdings("trend blend", closes, DAYS), {"mark": 3.16})


def test_a_history_inside_the_warm_up_is_refused_by_the_market_rung_with_no_figure() -> None:
    closes = _closes(0.08, 0.0)[:200]
    for days in (200, 2):  #: nothing held yet, and too few days to read at all
        part = closes[:days]
        judge_strategies.register(NAME, part, np.zeros_like(part), warm=200)
        h = Holdings(NAME, part, DAYS[:days])
        assert not judge_rung_market.holdings(h, {"left": 2.0})
        assert judge_results.RUNG_FIGURES["market"](h, {"left": 2.0})[0] is None


@pytest.mark.parametrize("opens", [False, True])
def test_a_rule_always_in_that_moves_its_weight_by_a_coin_is_no_better_than_chance(
    opens: bool,
) -> None:
    """At closes or at the next open. Never out of the market, so held or not held alone it seemed
    to have nothing to shuffle."""
    closes = _closes(0.08, 0.0)
    coin = np.random.default_rng(1).integers(0, 2, len(DAYS)) == 1
    asked = np.where(coin[:, None], _asks(~coin | coin, closes), _asks(~coin | coin, closes, 3000))
    shift = 0.004 * np.random.default_rng(2).standard_normal(closes.shape)
    how = How(fills=np.rint(closes * np.exp(shift)).astype(np.int64)) if opens else None
    judge_strategies.register(NAME, closes, asked.astype(np.int64), warm=1, how=how)
    rung = dict(judge_rung_chance.CHANCE_RUNG.marks)
    assert not judge_rung_chance.holdings(Holdings(NAME, closes, DAYS), rung)


def test_a_book_too_good_to_be_true_is_given_no_paper_trial_by_the_board(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Its luck figure stands over the trial's floor and short of the raised mark: a trial, had the
    board not stopped it as the ladder's own judge does. With the stop taken away it is one."""
    closes = _closes(0.45, 0.0)
    judge_strategies.register(NAME, closes, _asks(np.ones(len(DAYS), dtype=bool), closes))
    luck = next(r for r in judge_board.BOARD_RUNGS if r.name == judge_final.LUCK)
    luck = luck._replace(marks=(("mark", 99.0),))
    whole = {r.name: Said(True) for r in judge_board.BOARD_RUNGS}
    whole |= {"costs": Said(True, 1.0, 0.5), "survival": Said(True, 4.0, 3.0, 0.2)}

    def final() -> Verdict:
        said = judge_board._said(NAME, luck, False, closes, DAYS)
        return judge_final.final(whole, whole | {judge_final.LUCK: said}).verdict

    assert judge_rung_luck.too_good(Holdings(NAME, closes, DAYS).own_book()[0])
    assert final() is Verdict.REFUSED
    monkeypatch.setattr(judge_rung_luck, "too_good", lambda _: False)
    monkeypatch.setattr(judge_rung_luck, "paper_only", lambda _: False)
    assert final() is Verdict.PASSED  #: luck is a label (O742): the stop was the veto


def test_a_leak_held_a_few_days_is_stopped_with_its_idle_money_in_cash_or_in_none() -> None:
    """Held 3 days in 100, days it knew would rise: its yearly Sharpe over every day is under 2, on
    the days it held a fund far over. Money parked in the cash line is no fund held (RB-1057), and
    neither is a ten-millionth of noise on the days between."""
    on = np.random.default_rng(1).random(len(DAYS)) < 0.03
    moves = 0.01 * np.random.default_rng(2).standard_normal(len(DAYS))
    gains = np.column_stack([np.where(on, np.abs(moves) + 0.001, moves), np.full(len(on), 1e-4)])
    closes: Grid = np.rint(1_000_000 * np.cumprod(1 + gains, axis=0)).astype(np.int64)
    asked = _asks(np.append(on[2:], [False, False]), closes, FULL)
    for parked in (False, True):
        asked[:, 1] = FULL - asked[:, 0] if parked else 0
        judge_strategies.register(NAME, closes, asked, warm=1)
        book = Holdings(NAME, closes, DAYS).own_book()[0]
        assert book.exposed is not None and not (book.exposed ^ on)[3:].any()
        assert book.returns.mean() / book.returns.std() * YEAR**0.5 < 2
        assert judge_rung_luck.paper_only(book), parked
    rare = np.where(on, 0.01 * np.random.default_rng(3).standard_normal(len(on)) + 0.0045, 0.0)
    assert rare.mean() / rare.std() * YEAR**0.5 < 2
    for noise in (0.0, 1e-7 * np.random.default_rng(4).standard_normal(len(on))):
        assert judge_rung_luck.paper_only(judge_book.Book((), rare + noise))


@pytest.mark.parametrize("sliver", [0, 100])
def test_a_sliver_always_in_a_second_fund_is_no_day_held(sliver: int) -> None:
    """RB-1118: 1% kept in a second fund made every day a day held, and hid the leak. A day counts
    by what is at risk on it; a rule held half its days at 90% is barred neither way."""
    rng = np.random.default_rng(1)
    noise, rare = rng.standard_normal((len(DAYS), 2)), rng.random(len(DAYS)) < 0.03
    half = np.arange(len(DAYS)) // 60 % 2 == 0
    for on, share, sharpe in ((rare, FULL - sliver, 14.0), (half, FULL * 9 // 10, 1.4)):
        paid = 0.01 * np.where(on, sharpe / YEAR**0.5, 0.0)
        moves = np.column_stack([0.01 * noise + paid[:, None] * [1, 0], np.zeros(len(DAYS))])
        closes: Grid = np.rint(1_000_000 * np.cumprod(1 + moves, axis=0)).astype(np.int64)
        asked = _asks(np.append(on[2:], [False, False]), closes, share)
        asked[:, 1] = sliver
        judge_strategies.register(NAME, closes, asked, warm=1)
        book = Holdings(NAME, closes, DAYS).own_book()[0]
        assert book.exposed is not None and not (book.exposed ^ on)[3:].any()
        assert judge_rung_luck.paper_only(book) is (on is rare)


@pytest.mark.parametrize(
    ("held", "sharpe", "seed", "verdict"),
    [(0.03, 5.0, 0, "paper"), (0.03, 0.03**-0.5, 0, "paper"), (1.0, 2.6, 0, "refused")],
)
def test_too_good_on_the_days_it_is_held_bars_real_money_alone(
    held: float, sharpe: float, seed: int, verdict: str
) -> None:
    """RB-1118: a rare bug (a Sharpe of 5 on 3 days in 100) and a true yearly 1.0 held as seldom are
    the same book to any reading of its days. Both are kept from real money and both reach paper, as
    before the stop; one too good over all its days is refused paper too, as it always was."""
    rng = np.random.default_rng(seed)
    on, costs = rng.random(len(DAYS)) < held, 0.0022 * (held < 1)
    noise = rng.standard_normal(len(DAYS))
    paid = np.where(on, sharpe / YEAR**0.5, 0.0)
    moves = np.column_stack([0.01 * (noise - noise[on].mean() + paid) + costs * on, 0 * noise])
    closes: Grid = np.rint(1_000_000 * np.cumprod(1 + moves, axis=0)).astype(np.int64)
    judge_strategies.register(
        NAME, closes, _asks(np.append(on[2:], [held == 1, False]), closes, FULL), warm=1
    )
    luck = next(r for r in judge_board.BOARD_RUNGS if r.name == judge_final.LUCK)
    whole = {r.name: Said(True) for r in judge_board.BOARD_RUNGS}
    whole |= {"costs": Said(True, 1.0, 0.5), "survival": Said(True, 4.0, 3.0, 0.2)}
    answer = judge_rung_luck.holdings(Holdings(NAME, closes, DAYS), dict(luck.marks))
    said = judge_board._said(NAME, luck, answer, closes, DAYS)
    got = judge_final.final(whole, whole | {judge_final.LUCK: said})
    assert got.refused == (judge_final.LUCK,) and not answer
    wanted = {"paper": Verdict.PAPER_TRIAL, "refused": Verdict.REFUSED}[verdict]
    assert got.verdict is wanted and (said.paper_only or verdict == "refused")
    words = "too good on the days it is held: no real money until its paper record has shown it"
    assert (words in judge_board._luck_figure(NAME, closes, DAYS, 3.16)) is (verdict == "paper")


def test_on_the_boards_own_path_a_ride_ties_and_is_shut_and_a_timer_that_beats_it_is_not() -> None:
    """O734, the figures that decide a ticket: the board's book and its holding benchmark, paid the
    cash fund's gain alike, on the book's own capital."""
    costs = next(r for r in judge_board.BOARD_RUNGS if r.name == judge_final.PAID)
    noise = np.random.default_rng(1).normal(0, 0.003, len(DAYS))
    up = (np.arange(len(DAYS)) // 250) % 2 == 0
    moves = noise + np.where(up, 0.002, -0.002)
    first = np.rint(1_000_000 * np.exp(np.cumsum(moves))).astype(np.int64)
    cash = np.rint(1_000_000 * np.exp(np.cumsum(np.full(len(DAYS), 0.03 / YEAR)))).astype(np.int64)
    closes: Grid = np.column_stack([first, cash])
    every = np.ones(len(DAYS), dtype=bool)
    for name, days, beats in (("a ride", every, False), ("a timer", up, True)):
        judge_strategies.register(name, closes, _asks(days, closes), warm=1)
        said = judge_board._said(name, costs, True, closes, DAYS)
        assert said.figure is not None and said.mark is not None
        assert (said.figure - said.mark > judge_final.SAME) is beats, (name, said)
    near = {"luck": Said(False, 2.5, 3.16), "survival": Said(True, size=0.5)}
    for figure, mark in ((float("nan"), 0.1), (0.1, float("nan"))):
        said_all = near | {
            judge_final.PAID: Said(True, figure, mark),
            "walk": Said(False, 2.4, 3.16),
        }
        assert judge_final.final(said_all, said_all).verdict is Verdict.REFUSED
