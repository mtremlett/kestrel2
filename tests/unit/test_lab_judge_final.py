"""One strategy's final answer from all its rungs (PLUMB 10b-0)."""

import json
import tempfile
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from functools import partial
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from books_once import books_once

from desk import bars
from desk.store import Bar
from lab import (
    history_bars,
    judge_board,
    judge_book,
    judge_costs,
    judge_counted,
    judge_crash,
    judge_final,
    judge_kept,
    judge_luck,
    judge_rates,
    judge_results,
    judge_strategies,
    judge_trial,
    ladder,
    universe,
)
from lab.judge_final import Said, Silent, Verdict, final
from lab.judge_planted import PLANTED_CAPITAL, PlantedMarket, planted_market
from lab.worlds import YEAR

NAMES = ("costs", "luck", "years", "survival")


def _all(**over: Said) -> dict[str, Said]:
    base = {n: Said(True) for n in NAMES} | {"costs": Said(True, 1.0, 0.5)}
    base["luck"] = Said(True, 3.5, 3.16)
    base["survival"] = Said(True, size=0.25)
    return {**base, **over}


def test_one_strategy_gets_one_answer_with_its_reasons_and_size_and_a_silent_rung_is_a_fault() -> (
    None
):
    """Passed with its size; luck, chance and years are told and never vote (his 23 Dec, O742);
    too good or unread is still shut; a silent rung a named fault."""
    assert final(NAMES, _all()) == (Verdict.PASSED, (), 0.25)
    labels = _all(luck=Said(False, 1.9, 3.16), years=Said(False))
    assert final(NAMES, labels) == (Verdict.PASSED, (), 0.25)
    lost = final(NAMES, labels | {"costs": Said(False)})
    assert lost == (Verdict.REFUSED, ("costs",), 0.25)
    for figure in (None, 3.16, 9.0):
        stopped = final(NAMES, _all(luck=Said(False, figure, 3.16)))
        assert stopped.verdict is Verdict.REFUSED, figure
    with pytest.raises(Silent, match="years"):
        final(NAMES, {k: v for k, v in _all().items() if k != "years"})
    assert final(NAMES, _all(survival=Said(False, size=0.25))).verdict is Verdict.PASSED
    assert final(NAMES, _all(survival=Said(False))).verdict is Verdict.REFUSED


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
    hidden = judge_final.crash_of(_crashed(0.02), early, 1.0)
    none = judge_final.crash_of(_crashed(0.02), [], 1.0)
    for untold in (hidden, none):  #: not traded through, or none in its history: never real money
        assert not untold.passed and untold.note == "untested"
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
    assert judge_final.answer(strategy, named, 0) == (Verdict.PASSED, (), 0.3)
    assert judge_final.answer(strategy, [], 0) == (Verdict.PAPER_TRIAL, ("crash",), 0.3)
    assert judge_final.answer(*judge_final.crashed(0, 0.0), 0).verdict is Verdict.REFUSED


KEPT = Path(tempfile.gettempdir()) / "kestrel2_short_counts"  #: kept across runs


def test_the_final_answers_on_short_planted_markets_hold_their_frozen_rates(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """On 40 fixed seeds of 8-year markets with a crash named mid-market, no edge and a ride on the
    market each pass in at most 1 and reach the paper trial or better as counted, and a true
    edge of 1.0 passes in at least 2: the rates the door reads, measured 18 Dec (3 of 40 passed)."""
    rates = judge_final.SHORT_RATES
    books_once(monkeypatch)
    for kind in judge_final.PLANTED_KINDS:
        passed, trial = judge_final.short_counts(judge_kept.Store(KEPT), kind)
        if kind == "edge":
            assert passed >= rates[kind][0], (kind, passed)
        else:
            assert passed <= rates[kind][0], (kind, passed)
            assert trial <= rates[kind][1], (kind, trial)


def test_the_short_rates_count_is_answered_once_for_its_code_and_read_back_after(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """RB-931: the forty short planted markets of one kind are answered once for the code that
    made the count and read back after; another kind is counted on its own."""
    answered: list[int] = []

    def counted(*asked: Any) -> judge_final.Final:
        answered.append(asked[2])
        return judge_final.Final(Verdict.PASSED, (), 0.3)

    monkeypatch.setattr(judge_final, "answer", counted)
    first = judge_final.short_counts(judge_kept.Store(tmp_path), "edge")
    second = judge_final.short_counts(judge_kept.Store(tmp_path), "edge")
    assert first == second == (40, 40)
    assert len(answered) == 40, f"the short markets were answered {len(answered)} times"
    judge_final.short_counts(judge_kept.Store(tmp_path), "flat")
    assert len(answered) == 80, "a kind of its own is counted on its own"
    monkeypatch.setattr(judge_final, "_code_hash", lambda: "changed code")
    judge_final.short_counts(judge_kept.Store(tmp_path), "edge")
    assert len(answered) == 120, "changed code is counted again"
    names = {f.name for f in judge_final._sources()}
    assert {"worlds.py", "ladder.py", "store.py"} <= names, "the key reaches beyond judge_*"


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


def test_the_final_answers_record_holds_the_worst_fold_and_the_thin_volume_of_a_three_stretch_book(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Judged on the board's own path, a rule holding one line that gains, loses, then gains again
    is kept with the loss of its middle third, though it gained over all, and with the largest
    account a line of thin volume carries; twice the volume carries twice the account and changes
    no answer; no volume read is a fault said by name, never a figure."""
    monkeypatch.setattr(judge_board, "_up", lambda: judge_board.BOARD_RUNGS)
    n = 1500
    days = tuple(date(2015, 1, 1) + timedelta(i) for i in range(n))
    noise = np.random.default_rng(3).normal(0, 0.004, (n, 10))
    noise[:, 0] += np.where(np.arange(n) * 3 // n == 1, -0.001, 0.002)
    noise[:, -1] = 0.0  #: cash at nothing: the line's own gain is the book's
    closes = np.rint(100_000 * np.exp(np.cumsum(noise, axis=0))).astype(np.int64)
    decided = np.zeros_like(closes)
    decided[:, 0] = judge_book.TAKEN

    def kept(home: str, volume: int | None) -> dict[str, Any]:
        judge_strategies.register("planted", closes, decided)
        shares = None if volume is None else np.full_like(closes, volume)
        at = date(2026, 12, 24)
        row = judge_board._rows(
            ("planted",), closes, days, at, (), keep=tmp_path / home, volumes=shares
        )[0]
        text = (tmp_path / home / judge_final.VERDICTS).read_text(encoding="utf-8")
        (one,) = map(json.loads, text.splitlines())
        assert "worst fold -" in row, row
        return dict(one)

    try:
        thin, deep, unread = kept("thin", 10_000), kept("deep", 20_000), kept("unread", None)
    finally:
        judge_strategies.REGISTERED.clear()
    held = closes[1:, 0] / closes[:-1, 0] - 1
    middle = held[n // 3 : 2 * n // 3].mean() * YEAR * judge_book.TAKEN / judge_book.FULL
    assert held.mean() > 0 > thin["told"]["worst_fold"]
    assert thin["told"]["worst_fold"] == pytest.approx(middle, abs=0.03)
    # its first buy is 90% of a million pounds at about 1,000 a share: 900 shares, 100 are 1%
    assert 90_000 < thin["told"]["capacity"] < 125_000
    assert deep["told"]["capacity"] == pytest.approx(2 * thin["told"]["capacity"], rel=1e-6)
    assert unread["told"]["capacity"] is None and "volume" in unread["told"]["faults"][0]
    same = ("verdict", "rungs", "luck", "size")
    assert [thin[k] for k in same] == [deep[k] for k in same] == [unread[k] for k in same]


def test_paper_opens_to_any_gain_after_doubled_costs_and_real_money_only_to_every_rung() -> None:
    """TWO DOORS (O723, O725) on the rungs that vote (O742): a trial loses no money; a book too
    good to be true, or with no figure of luck, is a fault and enters neither."""
    no = Said(False, 0.1, 3.16)
    weak = _all(survival=no._replace(size=0.1), market=Said(False), walk=Said(False, 2.4, 3.16))
    got = final((*weak,), weak)
    assert got.verdict is Verdict.PAPER_TRIAL and set(got.refused) == {"market", "walk"}
    for shut in (
        {"costs": Said(False)},
        {"survival": no},
        *({n: Said(False, figure, 3.16)} for n in ("luck", "walk") for figure in (None, 3.16, 9.0)),
    ):
        assert final((*weak, *shut), weak | shut).verdict is Verdict.REFUSED, shut
    every = _all()
    assert final(every, every).verdict is Verdict.PASSED
    for name in set(every) - set(judge_final.LABELS):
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
    near = {
        "walk": Said(False, 2.4, 3.16),
        "luck": Said(True, 3.5, 3.16),
        "survival": Said(True, size=0.5),
    }
    for costs, door in (
        (Said(True, 0.06, 0.05), Verdict.PAPER_TRIAL),
        (Said(True, 0.05, 0.05), Verdict.REFUSED),
        (Said(True), Verdict.REFUSED),
    ):
        said = near | {"costs": costs}
        assert final(said, said).verdict is door
    ride = judge_final.costs_of(judge_final.riding(185))
    assert ride.figure is not None and ride.mark is not None and ride.figure <= ride.mark


def test_a_luck_figure_or_a_size_that_is_no_number_is_shut() -> None:
    nan = float("nan")
    for over in (
        {"luck": Said(False, nan, 3.16)},
        {"luck": Said(False, 9.0, nan)},
        *({"survival": Said(ok, size=size)} for ok in (True, False) for size in (nan, 0.0, -0.1)),
    ):
        assert final(NAMES, _all(**over)).verdict is Verdict.REFUSED, over


def test_no_skill_or_riding_book_passes_real_money_through_the_whole_ladder(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """His O742's one condition, asked by the board's own path, the one a real strategy takes (the
    joint take-off and every rung): books of no edge and books that only ride the market."""
    books_once(monkeypatch)
    for kind in ("none", "ride"):
        for seed in range(8):
            got = judge_rates.answered(kind, seed)
            assert got.final is not None and got.final.verdict is not Verdict.PASSED, (kind, seed)
    judge_strategies.REGISTERED.clear()


def test_the_best_of_a_thousand_no_edge_tries_is_refused_at_the_paper_door_and_a_true_edge_tried_as_often_passes() -> (  # noqa: E501 - the card names this check
    None
):
    """Seed 11's eight-year market with no edge reaches paper trial when judged alone; the same book
    told as the best of 1,000 tries is refused, luck named; a true edge of 1.0 tried as often still
    passes every rung (RB-831)."""
    flat, named = judge_final.crashed(11, 0.0, judge_final.SHORT_YEARS)
    assert judge_final.answer(flat, named, 11).verdict is Verdict.PAPER_TRIAL
    best = judge_final.answer(flat, named, 11, tries=1000)
    assert best.verdict is Verdict.REFUSED and "luck" in best.refused
    edge, crash = judge_final.crashed(0, 1.0)
    assert judge_final.answer(edge, crash, 0, tries=1000).verdict is Verdict.PASSED
