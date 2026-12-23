"""One strategy's final answer from all its rungs (PLUMB 10b-0)."""

import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from functools import partial
from pathlib import Path

import numpy as np
import pytest
import told_figures

from desk import bars
from desk.lines import LINES
from desk.store import Bar
from lab import (
    history_bars,
    judge,
    judge_book,
    judge_costs,
    judge_counted,
    judge_crash,
    judge_final,
    judge_luck,
    judge_results,
    judge_rung_survival,
    judge_trial,
    ladder,
    universe,
)
from lab.judge_final import Said, Silent, Verdict, final
from lab.judge_planted import PERIOD, PLANTED_CAPITAL, PlantedMarket, planted_market
from lab.rung import Answer
from lab.worlds import Plant

NAMES = ("costs", "luck", "years", "survival")


def _all(**over: Said) -> dict[str, Said]:
    base = {n: Said(True) for n in NAMES} | {"costs": Said(True, 1.0, 0.5)}
    base["luck"] = Said(True, 3.5, 3.16)
    base["survival"] = Said(True, size=0.25)
    return {**base, **over}


def test_one_strategy_gets_one_answer_with_its_reasons_and_size_and_a_silent_rung_is_a_fault() -> (
    None
):
    """Passed with its size; the paper trial for luck from 2 to its mark; refused naming each
    refusing rung; a silent rung a named fault; one planted market through every rung."""
    assert final(NAMES, _all()) == (Verdict.PASSED, (), 0.25)
    trial = final(NAMES, _all(luck=Said(False, 2.5, 3.16)))
    assert trial == (Verdict.PAPER_TRIAL, ("luck",), 0.25)
    low = _all(luck=Said(False, 1.9, 3.16))
    assert final(NAMES, low) == (Verdict.PAPER_TRIAL, ("luck",), 0.25)  #: it gains after costs
    lost = final(NAMES, low | {"costs": Said(False)})
    assert lost == (Verdict.REFUSED, ("costs", "luck"), 0.25)
    stopped = final(NAMES, _all(luck=Said(False, 4.0, 3.16)))
    assert stopped.verdict is Verdict.REFUSED  # too good: stopped, never a trial
    two = final(NAMES, _all(luck=Said(False, 2.5, 3.16), years=Said(False)))
    assert two == (Verdict.PAPER_TRIAL, ("luck", "years"), 0.25)
    none = final(NAMES, _all(survival=Said(False)))
    assert none == (Verdict.REFUSED, ("survival",), None)  #: no size to trade it at
    silent = _all()
    del silent["years"]
    with pytest.raises(Silent, match="years"):
        final(NAMES, silent)
    said = judge_final.through(judge.market(1, Plant(1.0)), judge.WRITTEN, 1)
    names = {
        "span",
        "costs",
        "luck",
        "years",
        "survival",
        "stress",
        "alive",
        "walk",
        "command",
        "chance",
        "market",
    }
    assert set(said) == names
    assert said["luck"].figure is not None and said["survival"].size is not None
    got = final(said, said)
    assert got.verdict in (Verdict.PASSED, Verdict.PAPER_TRIAL, Verdict.REFUSED)


def test_the_costs_rung_is_asked_of_the_strategys_own_book_and_not_of_its_probe() -> None:
    """A planted strategy whose edge outlives doubled costs passes; one that loses after them
    is refused: each read from the strategy's holdings."""
    assert all(judge_final.costs_of(planted_market(s, 1.0)).passed for s in range(5))
    assert not any(judge_final.costs_of(planted_market(s, -0.5)).passed for s in range(5))
    # seeds 0 and 16 at Sharpe 0.2 gain at the desk's costs and lose it at doubled costs
    for seed in (0, 16):
        m = planted_market(seed, 0.2)
        desk = judge_costs.read(m.closes, m.weights, PLANTED_CAPITAL, judge_book.Costs())
        assert desk.gain > 0 and not judge_final.costs_of(m).passed


def test_the_final_answer_asks_the_market_and_walk_forward_rungs_of_the_strategys_own_book() -> (
    None
):
    """No edge: refused with the market rung named; a true edge: refused by neither; a rung left
    silent is a fault by name."""
    names = judge_final.STRATEGY_RUNGS
    none = judge_final.asked(planted_market(0, 0.0), [], 0.25)
    got = final(names, none)
    assert got.verdict is Verdict.REFUSED and "market" in got.refused
    edge = judge_final.asked(planted_market(0, 1.5), [], 0.25)
    assert final(names, edge).refused == ("crash",)  # no crash named: untested, never survived
    del edge["walk"]
    with pytest.raises(Silent, match="walk"):
        final(names, edge)


def _crashed(fall: float) -> PlantedMarket:
    """A planted strategy whose line falls `fall` over 30 sessions of a held spell in year 12."""
    m = planted_market(0, 1.5)
    first = 84 * 12 * 3 + 2
    cut = np.ones(len(m.closes))
    cut[first : first + 30] = 1 - fall * np.linspace(0, 1, 30)
    cut[first + 30 :] = 1 - fall
    closes = np.rint(m.closes * cut[:, None]).astype(np.int64)
    book = judge_book.run(closes, m.weights, PLANTED_CAPITAL, judge_book.Costs())
    return PlantedMarket(closes, m.weights, book)


def test_the_final_answer_asks_the_crash_rung_at_the_size_survival_names_and_an_untested_crash_is_never_a_pass() -> (  # noqa: E501 - the card names this check
    None
):
    """A book losing over a fifth of the capital in a named crash is refused naming the crash
    rung; a milder one is not; one before trading is untested, never a pass."""
    first = 84 * 12 * 3 + 2
    crash = [judge_crash.Crash("planted", first, first + 30)]
    deep = judge_final.crash_of(_crashed(0.9), crash, 1.0)
    mild = judge_final.crash_of(_crashed(0.02), crash, 1.0)
    assert not deep.passed and mild.passed
    assert judge_final.crash_of(_crashed(0.9), crash, 0.01).passed  # the size scales the book
    early = [judge_crash.Crash("early", 5, 40)]
    assert not judge_final.crash_of(_crashed(0.02), early, 1.0).passed
    got = final(judge_final.STRATEGY_RUNGS, judge_final.asked(_crashed(0.9), crash, 1.0))
    assert "crash" in got.refused


def test_one_seeded_strategy_is_answered_by_every_rung_on_one_market_with_a_crash_it_trades_through() -> (  # noqa: E501 - the card names this check
    None
):
    """A true edge of 1.0 on seed 0 passes every rung that stands, its crash survived and none
    silent; the same market with no crash named is kept from real money by the crash rung alone; no
    edge that loses after costs is refused."""
    strategy, named = judge_final.crashed(0, 1.0)
    said = judge_final.asked(strategy, named, 0.3)
    assert set(said) == set(judge_final.STRATEGY_RUNGS) and said["crash"].passed
    assert judge_final.answer_on_one_market(0, 1.0) == (Verdict.PASSED, (), 0.3)
    assert judge_final.answer(strategy, [], 0) == (Verdict.PAPER_TRIAL, ("crash",), 0.3)
    assert judge_final.answer_on_one_market(0, 0.0).verdict is Verdict.REFUSED


def test_a_book_only_luck_refuses_at_a_figure_from_two_to_its_mark_is_given_the_paper_trial() -> (
    None
):
    """Luck alone refusing at 2 to its mark is the paper trial; any other rung refusing too (the
    market or the walk) is named; under 2 too, gaining after costs."""
    names = (judge_final.LUCK, judge_final.SURVIVAL, *judge_final.STRATEGY_RUNGS)
    base = {n: Said(True) for n in names} | {"costs": Said(True, 1.0, 0.5)}
    base["survival"] = Said(True, size=0.25)
    for fig in (2.0, 2.9):
        said = {**base, "luck": Said(False, fig, 3.16)}
        assert final(names, said) == (Verdict.PAPER_TRIAL, ("luck",), 0.25)
    for other in judge_final.STRATEGY_RUNGS:
        said = {**base, "luck": Said(False, 2.5, 3.16), other: Said(False)}
        door = Verdict.REFUSED if other in ("costs", "walk") else Verdict.PAPER_TRIAL
        assert final(names, said) == (door, ("luck", other), 0.25)
    under = final(names, {**base, "luck": Said(False, 1.99, 3.16)})
    assert under.verdict is Verdict.PAPER_TRIAL and under.refused == ("luck",)
    for seed in range(4):
        got = judge_final.answer_on_one_market(seed, 0.0)
        assert got.verdict is not Verdict.PASSED


def test_a_book_the_walk_refuses_at_a_figure_from_two_to_its_mark_is_given_the_paper_trial() -> (
    None
):
    """The walk refusing at 2 to its unchanged mark, alone or beside luck in its own trial range,
    is the paper trial naming both; under 2 too, for it gains after costs (O725); the walk's answer
    carries its figure and its mark."""
    names = (judge_final.LUCK, judge_final.SURVIVAL, *judge_final.STRATEGY_RUNGS)
    base = {n: Said(True) for n in names} | {"costs": Said(True, 1.0, 0.5)}
    base["survival"] = Said(True, size=0.25)
    walk = judge_final.WALK
    for fig in (2.0, 3.0):
        said = {**base, walk: Said(False, fig, 3.16)}
        assert final(names, said) == (Verdict.PAPER_TRIAL, (walk,), 0.25)
    both = {**base, "luck": Said(False, 2.5, 3.16), walk: Said(False, 2.4, 3.16)}
    assert final(names, both) == (Verdict.PAPER_TRIAL, ("luck", walk), 0.25)
    for weak in (Said(False, 1.99, 3.16), Said(False)):
        got = final(names, {**base, walk: weak})
        door = Verdict.PAPER_TRIAL if weak.figure else Verdict.REFUSED  #: unread is a fault
        assert got.verdict is door and got.refused == (walk,)
    market = {**base, walk: Said(False, 2.5, 3.16), judge_final.MARKET: Said(False)}
    assert final(names, market).verdict is Verdict.PAPER_TRIAL
    assert final(names, market | {"costs": Said(False)}).verdict is Verdict.REFUSED
    told = judge_final.walk_of(judge_final.crashed(0, 1.0, judge_final.SHORT_YEARS)[0])
    assert told.figure is not None and told.mark is not None and told.mark >= 3.16


def test_a_book_walk_or_survival_refuses_at_a_figure_from_two_to_its_mark_is_given_the_paper_trial() -> (  # noqa: E501 - the card names this check
    None
):
    """At a true 0.7, a book the walk alone refuses in range, and one survival and the walk refuse
    in range, are each the paper trial; survival's figure reaches its mark exactly when it passes;
    under 2, or with no figure, it is named; no edge in 200 passes, and one is on trial only when it
    gains after doubled costs."""
    trial = judge_final.Verdict.PAPER_TRIAL
    assert judge_final.answer_on_one_market(15, 0.7) == (trial, ("walk",), 0.3)
    both = judge_final.answer_on_one_market(
        32, 0.7
    )  #: seed 1's survival passes at the desk's costs
    assert both[:2] == (trial, ("survival", "walk"))
    for seed in (0, 1, 2, 3, 32):
        book = judge_final.crashed(seed, 0.7)[0].book
        read = judge_rung_survival.read(book, seed, 3 * 252 / PERIOD)
        assert read.figure is not None and read.mark is not None
        assert read.passes == (read.figure >= read.mark)
        assert seed != 32 or (2 <= read.figure < read.mark and both.size == read.size)
    names = (judge_final.LUCK, judge_final.SURVIVAL, *judge_final.STRATEGY_RUNGS)
    base = {n: Said(True) for n in names} | {"costs": Said(True, 1.0, 0.5)}
    for weak in (Said(False, 1.99, 3.2, 0.3), Said(False, 0.1, 3.2, 0.1), Said(False)):
        got = final(names, {**base, "survival": weak})
        assert got.verdict is (trial if weak.size else Verdict.REFUSED), "a trial needs a size"
        assert got.refused == ("survival",)
    flat = [judge_final.answer_on_one_market(s, 0.0) for s in range(200)]
    assert not any(got.verdict is Verdict.PASSED for got in flat)
    assert all("costs" not in got.refused for got in flat if got.verdict is trial)


def test_the_final_answers_on_short_planted_markets_hold_their_frozen_rates() -> None:
    """On 40 fixed seeds of 8-year markets with a crash named mid-market, no edge and a ride on the
    market each pass in at most 1 and reach the paper trial or better as counted, and a true
    edge of 1.0 passes in at least 2: the rates the door reads, measured 18 Dec (3 of 40 passed)."""
    better = (Verdict.PASSED, Verdict.PAPER_TRIAL)
    years, rates = judge_final.SHORT_YEARS, judge_final.SHORT_RATES
    for kind, (sharpe, ride) in {
        "flat": (0.0, False),
        "rides": (0.0, True),
        "edge": (1.0, False),
    }.items():
        got = []
        for seed in judge_final.SHORT_SEEDS:
            strategy, named = judge_final.crashed(seed, sharpe, years)
            if ride:
                strategy = judge_final.riding(seed, years)
            got.append(judge_final.answer(strategy, named, seed).verdict)
        passed, trial = got.count(Verdict.PASSED), sum(v in better for v in got)
        if kind == "edge":
            assert passed >= rates[kind][0], (kind, passed)
        else:
            assert passed <= rates[kind][0], (kind, passed)
            assert trial <= rates[kind][1], (kind, trial)


def test_the_vault_is_read_once_by_the_final_judge_and_never_by_a_search(tmp_path: Path) -> None:
    """The last year of made-up bars, some past the window's end: a sealed door never gives one, on
    one date for every line; it is opened for a strategy the ladder as it is now passed, once, the
    day and the code written before a bar is given; a second time is refused by name, under any
    code and whatever has been kept since."""
    one, two = universe.UNIVERSE[:2]
    close, at = Decimal(10), datetime(2026, 12, 22, tzinfo=UTC)
    days = [ladder.END - timedelta(n) for n in range(800, -31, -1)]
    with bars.writing(tmp_path / bars.LIVE) as opened:
        for line, its in ((one, days), (two, days[:700])):  #: the second line ended early
            opened.days(line, [Bar(d, close, close, close, close, 0) for d in its])
    judging, sealed_to = history_bars.reader(tmp_path, sealed=True), history_bars.SEALED_TO
    assert sealed_to == ladder.END - history_bars.VAULT
    assert isinstance(judging, history_bars.Daily)
    for line in (one, two):
        assert judging(line)[-1].day == judging.traded(line)[-1].day == sealed_to
    with pytest.raises(ValueError, match="sealed"):
        history_bars.reader(tmp_path, bars.FIVE, sealed=True)

    def kept(verdict: Verdict, code: str) -> None:
        judge_final.record(tmp_path, "a rule", judge_final.Final(verdict, (), 0.3), {}, at)
        judge_results.keep(tmp_path, "a rule", verdict.value, {}, at.date(), code)

    look, mark = partial(judge_trial.open_last_year, tmp_path, "a rule", at), judge_counted.mark()
    refused = (Verdict.PASSED, mark, ("red",)), (Verdict.PASSED, "old", ())
    for verdict, code, faults in (*refused, (Verdict.PAPER_TRIAL, mark, ())):
        judge_counted.keep(tmp_path, mark, {}, faults, at)
        kept(verdict, code)
        with pytest.raises(judge_trial.NotEarned, match="a rule"):
            look()
    assert not (tmp_path / judge_trial.OPENED).exists()
    kept(Verdict.PASSED, mark)
    door = look()
    (written,) = (tmp_path / judge_trial.OPENED).iterdir()
    assert json.loads(written.read_text(encoding="utf-8")) == {
        "strategy": "a rule",
        "opened": at.isoformat(),
        "code": mark,
        "from": (sealed_to + timedelta(1)).isoformat(),
        "to": ladder.END.isoformat(),
    }
    assert door(one)[-1].day == ladder.END
    with pytest.raises(judge_trial.VaultSeen, match=f"a rule.*2026-12-22.*{mark}"):
        look()
    kept(Verdict.REFUSED, "newer")
    with pytest.raises(judge_trial.VaultSeen, match="a rule"):
        look()


def _one_stretch(seed: int) -> PlantedMarket:
    """A strategy whose edge lives in the third of six stretches alone: flat everywhere else."""
    edge, flat = planted_market(seed, 3.0), planted_market(seed, 0.0)
    n = len(edge.closes)
    logs = [np.diff(np.log(m.closes[:, 0].astype(np.float64))) for m in (edge, flat)]
    moves = np.where(np.arange(1, n) * 6 // n == 2, *logs)
    closes = np.rint(10_000 * np.exp(np.concatenate(([0.0], np.cumsum(moves))))).astype(np.int64)
    book = judge_book.run(closes[:, None], edge.weights, PLANTED_CAPITAL, judge_book.Costs())
    return PlantedMarket(closes[:, None], edge.weights, book)


def test_the_answer_tells_the_worst_purged_fold_the_capacity_and_each_unseen_line_beside_an_unchanged_answer() -> (  # noqa: E501 - the card names this check
    None
):
    """Beside an unchanged answer: an edge living in one stretch shows the loss of its worst
    purged fold, a thin line its capacity in pounds, and a strategy earning on its own line alone
    is told flat on two unseen lines by name; none unseen is said, a figure not made a fault."""
    line = next(x for x in LINES if x.symbol == "VUSA")
    flat = {f"FLAT{s}": planted_market(s, 0.0).closes for s in (11, 12)}
    deep = told_figures.Shown(line, 10**9, flat)
    steady = planted_market(3, 1.0)
    answer, told = told_figures.answered(steady, [], 3, deep)
    assert answer == judge_final.answer(steady, [], 3)
    assert told.worst_fold is not None and told.worst_fold > 0, told
    assert [(n, a) for n, a, _ in told.unseen] == [("FLAT11", Answer.FAIL), ("FLAT12", Answer.FAIL)]
    assert "FLAT11" in told.words and not told.faults, told
    worst = told_figures.told(_one_stretch(3), deep).worst_fold
    assert worst is not None and worst < 0, worst
    thin = told_figures.told(steady, deep._replace(volume=2_000, unseen={}))
    assert told.capacity is not None and thin.capacity is not None
    assert thin.capacity < 50_000 < told.capacity, (thin.capacity, told.capacity)
    assert (
        f"{thin.capacity:,.0f} pounds" in thin.words and "no line it was never tuned" in thin.words
    )
    none = told_figures.told(planted_market(3, 0.0), deep)
    assert none.capacity is None and any(f.startswith("capacity:") for f in none.faults), none


def test_paper_opens_to_any_gain_after_doubled_costs_and_real_money_only_to_every_rung() -> None:
    """TWO DOORS (O723, O725, his 23 Dec): a trial loses no money. Real money is as strict as it
    was; a book too good to be true, or with no figure of luck, is a fault and enters neither."""
    no = Said(False, 0.1, 3.16)
    weak = _all(luck=no, survival=no._replace(size=0.1), market=Said(False), walk=no)
    got = final(weak, weak)
    assert got.verdict is Verdict.PAPER_TRIAL and set(got.refused) >= {"luck", "survival", "market"}
    for shut in (
        {"costs": Said(False)},
        {"survival": no},
        *({n: Said(False, figure, 3.16)} for n in ("luck", "walk") for figure in (None, 3.16, 9.0)),
    ):
        assert final(weak, weak | shut).verdict is Verdict.REFUSED, shut
    every = _all()
    assert final(every, every).verdict is Verdict.PASSED
    for name in every:
        one = every | {name: Said(False, 0.1, 3.16)}
        assert final(one, one).verdict is not Verdict.PASSED, f"{name} refused and it passed"


def test_the_walk_of_a_strategys_book_refuses_by_its_mark_only_where_a_setting_was_chosen(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """O723: nothing chosen, nothing to walk; the same weak figure still refuses a rule whose
    settings were chosen."""
    weak = _one_stretch(3)
    monkeypatch.setattr(judge_luck, "read", lambda *_: judge_luck.Read(0.5, 3.16))
    for chosen, passes in ((False, True), (True, False)):
        monkeypatch.setattr(judge_final, "_plants", lambda _, c=chosen: c)
        got = judge_final.walk_of(weak)
        assert got.passed is passes and got.figure == 0.5, chosen


def test_paper_is_shut_to_a_book_that_does_no_better_than_holding_its_own_lines() -> None:
    """His yes of 23 Dec 2026 (O734): a trial needs a higher Sharpe than buying the same lines
    and keeping them; a book that only rides them is refused, as is one with the figures unread."""
    near = {"luck": Said(False, 2.5, 3.16), "survival": Said(True, size=0.5)}
    for costs, door in (
        (Said(True, 0.06, 0.05), Verdict.PAPER_TRIAL),
        (Said(True, 0.05, 0.05), Verdict.REFUSED),
        (Said(True), Verdict.REFUSED),
    ):
        said = near | {"costs": costs}
        assert final(said, said).verdict is door
    ride = judge_final.costs_of(judge_final.riding(185))
    assert ride.figure is not None and ride.mark is not None and ride.figure <= ride.mark
