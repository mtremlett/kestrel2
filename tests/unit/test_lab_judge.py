"""The new ladder's door: no real prices while a planted answer is empty or wrong."""

from __future__ import annotations

import time
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pytest
from numpy.typing import NDArray

from lab import (
    judge,
    judge_board,
    judge_book,
    judge_costs,
    judge_crash,
    judge_final,
    judge_luck,
    judge_market,
    judge_rung_costs,
    judge_rung_crash,
    judge_rung_luck,
    judge_rung_market,
    judge_rung_survival,
    judge_rung_walk,
    judge_rung_years,
    judge_survival,
    judge_tries,
    judge_walk,
    judge_years,
)
from lab.judge import PLANTED, Answer, Rung
from lab.judge_kept import Store
from lab.judge_planted import planted_market
from lab.worlds import (
    BROKEN,
    FALSE,
    HISTORY,
    MENDED,
    SESSIONS,
    UNIT_FAULTS,
    YEAR,
    Plant,
    SettingsMarket,
    World,
    dates,
    make,
    settings_market,
)

SHIPPED = dict(judge.OWNER)  #: the owners as shipped, before a test swaps them
MARKS = (("floor", 2e-4),)


def _yes(*_: object) -> bool:
    return True


def _no(*_: object) -> bool:
    return False


def _follows(world: World, marks: dict[str, float]) -> bool:
    r = world.returns
    return float((np.sign(r[:, :-1]) * r[:, 1:]).mean()) > marks["floor"]


ASKED = {w: p for w, p in PLANTED.items() if w not in FALSE}  #: the false edges are others' rows
FOLLOW = Rung("follow", MARKS, _follows, ASKED)
OWN: dict[str, str] = dict.fromkeys(
    ("none", "ride", *BROKEN, *HISTORY, *MENDED), "follow"
)  #: the one rung that must refuse each
RIGHT = (MARKS, {w: Answer(OWN.get(w) != "follow", 1.0, 3) for w in ASKED})


@pytest.fixture(autouse=True)
def _owners(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(judge, "OWNER", OWN)


CALLS: list[str] = []  #: cleared by each test that reads it
BUILDS: list[int] = []  #: each time the planted ladder's walk is really built, never read back
_BUILT: dict[tuple[object, ...], judge_walk.Walk] = {}
_BUILD = judge_rung_walk.walked


def _shared_walk(
    market: SettingsMarket, settings: tuple[int, ...] = judge_rung_walk.SET
) -> judge_walk.Walk:
    """The walk of one planted market is built once and shared by every slow case that asks."""
    key = (market.gains.tobytes(), settings, judge_walk._known)
    if key not in _BUILT:
        BUILDS.append(1)
        _BUILT[key] = _BUILD(market, settings)
    return _BUILT[key]


@pytest.fixture(autouse=True)
def _share_the_ladder(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(judge_rung_walk, "walked", _shared_walk)


def _real() -> str:
    CALLS.append("started")
    return "judged"


_V = judge_final.Verdict
_HELD: judge.Finals = {  #: final answers at the frozen rates: a column case asks no strategy
    k: (judge_final.Final(_V.PASSED if k == "edge" else _V.REFUSED, (), None),) * 2
    for k in judge_final.SHORT_RATES
}


def _refused(rung: Rung, column: judge.Column | None, why: str) -> None:
    """The door shuts on a table with this fault, names it, and starts no real set."""
    with pytest.raises(ValueError, match=why):
        judge.go((rung,), {} if column is None else {rung.name: column}, _real, lambda: _HELD)
    assert not CALLS


def test_no_set_of_real_prices_starts_while_one_planted_world_has_no_right_answer_yet() -> None:
    """PF06 a rung named but never run, or stubbed to a pass, is refused; PF07 an answer has no
    default; PF08 real prices never start while a column is empty, wrong or its marks moved."""
    CALLS.clear()
    _refused(FOLLOW, None, "follow: column empty")
    _refused(FOLLOW, (MARKS, {}), "column empty")
    _refused(FOLLOW._replace(judge=_yes), RIGHT, "none must refuse")
    wrong = (MARKS, {**RIGHT[1], "ride": Answer(True, 1.0, 3)})
    _refused(FOLLOW, wrong, "no usable answer for ride")
    _refused(FOLLOW, (MARKS, {"none": RIGHT[1]["none"]}), "no usable answer for edge-1.0")
    _refused(FOLLOW._replace(marks=(("floor", 1e-4),)), RIGHT, "marks moved")
    edges = {w: Answer(True, 1.0, 3) for w in PLANTED if w[0] == "e"}
    for bad in (Answer(False, 0.0, 3), Answer(False, float("nan"), 3), Answer(False, 1.0, 2)):
        stub = (MARKS, {**edges, "none": bad, "ride": RIGHT[1]["ride"]})
        _refused(FOLLOW._replace(judge=_yes), stub, "no usable answer for none")
    _refused(FOLLOW._replace(judge=_no), RIGHT, "edge-1.0 must pass")
    with pytest.raises(ValueError, match="no rung"):
        judge.go((), {}, _real, lambda: _HELD)
    assert judge.go((FOLLOW,), {"follow": RIGHT}, _real, lambda: _HELD) == "judged" and CALLS == [
        "started"
    ]


def test_the_door_shuts_on_a_broken_rung_or_a_missed_frozen_rate_in_the_final_answers_on_small_markets(  # noqa: E501 the card names it
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The door asks every planted strategy's final answer on the short markets: open on the
    shipped rungs; shut naming the walk when it is broken to refuse all; shut when a frozen rate
    is missed or a kind gives no answer; one short run of each, inside the check's time."""
    CALLS.clear()
    shipped = judge.short_finals()
    assert judge.go((FOLLOW,), {"follow": RIGHT}, _real, lambda: shipped) == "judged"
    stricter = {**judge_final.SHORT_RATES, "edge": (len(judge_final.SHORT_SEEDS), 40)}
    assert "edge" in judge.missed(shipped, stricter)[0]
    assert judge.missed(shipped, {}) == [f"no frozen rate for {k}" for k in judge.SHORT_KINDS]
    monkeypatch.setattr(judge_final, "walk_of", lambda _: judge_final.Said(False))
    for finals, why in (
        (judge.short_finals, "edge .* refused most by walk"),
        (lambda: {**shipped, "rides": ()}, "no final answer for rides"),
        (lambda: {**shipped, "none": shipped["edge"]}, "none .* passed 3"),
    ):
        with pytest.raises(ValueError, match=why):
            judge.go((FOLLOW,), {"follow": RIGHT}, _real, finals)
    assert CALLS == ["started"]


def test_a_passed_strategys_daily_account_is_the_desks_own_to_the_penny() -> None:
    """PF75: passed or on trial, a strategy goes on only when the desk's own engine gives its daily
    account to the penny, with buys, sales, a split and a holiday; a cost left out of either is
    named by its day and nothing is sent; a refused one is lived and sent nowhere."""
    closes = np.array([[10000, 20000] * 6, [20000] * 5 + [10000] * 7], dtype=np.int64).T.copy()
    weights, splits, sat = np.zeros_like(closes), np.ones_like(closes), np.ones_like(closes, bool)
    weights[1:8, 0], weights[2:11, 1], sat[3, 0], closes[3, 0], splits[5, 1] = 4000, 4000, 0, 1, 2
    final = [judge_final.Final(v, (), None) for v in _V]  #: line 0 shut on day 3, line 1 split
    got = [judge.sent_on(f, closes, weights, f.verdict.name.lower, sat, splits) for f in final]
    assert got == ["passed", "paper_trial", None]
    for left in ({"costs": judge_book.Costs(0, 0, 0)}, {"desk_charged": False}):
        with pytest.raises(ValueError, match="day 1: the ladder's .*p, the desk's .*p, 11 of 12"):
            judge.sent_on(
                final[0], closes, weights, lambda: pytest.fail("sent"), sat, splits, **left
            )


def test_each_strategy_shows_its_answer_at_every_rung_that_stands_and_no_row_is_a_pass_while_one_is_missing(  # noqa: E501 the card names it
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A row shows each standing rung's own answer and reason, the rest counted; a rung with a
    planted answer wrong has no column; a pass is read only when no rung is missing."""
    shut = Rung("shut", MARKS, _yes)
    table: dict[str, judge.Column] = {"follow": RIGHT, "shut": RIGHT}
    row = judge.show("trend", (FOLLOW, shut), table, _yes)
    assert "follow yes (floor 0.0002); 1 rungs still to come; no verdict yet" in row
    assert "shut" not in row.split(";")[0] and "pass" not in row.replace("passes every", "")
    changed: dict[str, judge.Column] = {
        "follow": (MARKS, {**RIGHT[1], "edge-0.4": Answer(False, 1.0, 3)})
    }
    assert "1 rungs still to come" in judge.show("trend", (FOLLOW,), changed, _yes)
    market = judge.market(0, PLANTED["edge-1.0"])  #: each cell is the rung asked by itself
    alone = FOLLOW.judge(market, dict(MARKS))
    row = judge.show("t", (FOLLOW,), {"follow": RIGHT}, lambda r: r.judge(market, dict(r.marks)))
    assert f"follow {'yes' if alone else 'no'} " in row
    assert row.endswith("passes every rung") == alone
    every = judge.show("t", (FOLLOW,), {"follow": RIGHT}, _yes)  #: the one planned rung stands
    assert every == "t: follow yes (floor 0.0002); 0 rungs still to come; passes every rung"
    assert judge.show("t", (FOLLOW,), {"follow": RIGHT}, _no).endswith("no verdict yet")
    assert judge.show("t", (), {}, _yes).endswith("no verdict yet")
    monkeypatch.setattr(
        judge, "OWNER", SHIPPED
    )  #: every rung the ladder plans counts, written or not
    whole = judge.show("t", (FOLLOW,), {"follow": RIGHT}, _yes)
    assert (
        whole.endswith("no verdict yet") and "rungs still to come" in whole and "12 rungs" in whole
    )


def test_the_board_names_for_each_planted_market_the_one_rung_that_must_refuse_it() -> None:
    """PF04 a market refused by another rung is wrong; PF05 a rung that refuses every true edge is
    wrong on them; a rung broken on purpose is red on the board."""
    other = Rung("other", MARKS, _no)
    one = judge.board((FOLLOW,), 1)
    assert set(one["follow"]) == set(ASKED) and all(a == (1, 1) for a in one["follow"].values())
    shut = judge.board((FOLLOW._replace(judge=_no), other), 1)  #: broken on purpose
    assert shut["follow"]["edge-1.0"] == (0, 1) and shut["follow"]["none"] == (1, 1)
    assert shut["other"]["none"] == (0, 1) and shut["other"]["edge-1.0"] == (0, 1)
    assert "follow: edge-1.0 1/1" in judge.render(one)


def test_one_rung_on_one_planted_market_answers_within_five_seconds() -> None:
    """The board's smallest step: one rung on one seed of one market."""
    began = time.perf_counter()  # clock: the limit the card sets
    judge.board((FOLLOW,), 1)
    assert time.perf_counter() - began < 5  # clock: the limit the card sets


def test_one_rung_on_every_planted_market_answers_within_two_minutes() -> None:
    """A rung on all its markets, three seeds each; every rung stays under ten minutes."""
    began = time.perf_counter()  # clock: the limit the card sets
    judge.board((FOLLOW,), 3)
    assert time.perf_counter() - began < 120  # clock: the limit the card sets


def test_the_command_refuses_a_line_of_two_units_by_name_and_judges_a_true_fall_and_a_recorded_split(  # noqa: E501 the card names it
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """PF14 pounds turning to pence, or one day of it, is refused by day and prices; PF15 a true 70%
    fall is judged; PF16 five splits nobody recorded are refused, a recorded one judged."""
    refused = {"pence": (2, 8), "turn": (5, 9), **{f: (5, 9) for f in UNIT_FAULTS[2:]}}
    for seed in range(20):
        for fault in (*refused, "fall", "recorded", "none", *HISTORY):
            plant = Plant(None, fault=None if fault == "none" else fault)
            world = make(seed, plant)
            got = judge.read_units(world)
            named = [f"line-{refused[fault][0]}"] if fault in refused else []
            assert [x.line for x in got.left] == named
            both = got.count + judge.read_histories(world).count
            assert judge.market(seed, plant).prices.shape[0] == 10 - both
            assert len(got.fit) == 10 - got.count
            if fault in refused:  #: the day and both prices are said
                line, year = refused[fault]
                t = year * YEAR
                say = f"s{t:05d}: {world.prices[line, t - 1]} to {world.prices[line, t]}, "
                assert got.left[0].why.startswith(say)
    kept = judge.market(0, Plant(None, fault="recorded")).prices[5]  #: mended, never a 67% fall
    assert kept[9 * YEAR] / kept[9 * YEAR - 1] == pytest.approx(1.0)
    assert SHIPPED["pence"] == "command"  #: the command refuses it, no rung ever sees the line
    seen: list[int] = []

    def count(world: World, _: dict[str, float]) -> bool:
        seen.append(len(world.prices))
        return True

    seeing = Rung("seeing", MARKS, count)
    judge.board((seeing,), 1)
    assert seen[list(PLANTED).index("pence")] == 9, "the pence line is left out of the market"
    seen.clear()
    monkeypatch.setattr(judge, "READER", lambda *_: None)  #: the reader left out on purpose
    judge.board((seeing,), 1)
    assert seen[list(PLANTED).index("pence")] == 10, "the pence market is seen to be caught"


def test_the_command_names_a_young_a_holed_and_a_wrongly_adjusted_line_and_judges_the_rest() -> (
    None
):
    """PF17 a line six months old is too young and the rest judged; PF18 five missing sessions are
    named, never filled; PF19 adjusted prices for a traded figure are refused; PF20 a market's own
    first, last or middle gap leaves no line out; PF21 a line left out holds back no other."""
    said = {"young": (3, "too young"), "missing": (5, "5 sessions missing"), "adjusted": (8, "")}
    for seed in range(20):
        for fault in (*HISTORY, *MENDED, "none"):
            plant = Plant(None, fault=None if fault == "none" else fault)
            got = judge.read_histories(make(seed, plant))
            line, why = said.get(fault, (None, ""))
            assert [x.line for x in got.left] == ([] if line is None else [f"line-{line}"])
            assert len(got.fit) == 10 - got.count == len(judge.market(seed, plant).prices)
            if line is not None:
                assert why in got.left[0].why
    holes = judge.read_histories(make(0, Plant(None, fault="missing"))).left[0].missing
    assert holes == tuple(f"s{10 * YEAR + i:05d}" for i in range(5))
    why = judge.read_histories(make(0, Plant(None, fault="adjusted"))).left[0].why
    assert "adjusted prices offered for a figure from traded prices" in why


def _only(world: str) -> tuple[Rung, judge.Column]:
    """The costs rung asked of one planted world, and its column of the frozen answer."""
    marks, answers = judge.DOOR_COLUMNS["costs"]
    rung = judge_rung_costs.COSTS._replace(asked={world: judge_rung_costs.COSTED[world]})
    return rung, (marks, {world: answers[world]})


def test_an_edge_thinner_than_twice_its_costs_is_refused_over_many_planted_worlds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """PF30 costs are read at the desk's one schedule, doubled, never half of it; PF31 only that
    schedule prices the verdict, no other broker's; PF32 the answer is the whole book's mean gain
    with every cost doubled, shown with how many times costs could rise, never a raw figure."""
    monkeypatch.setattr(judge, "OWNER", SHIPPED)  #: the owners as shipped, costs-1.5 its own
    rung, column = _only("costs-1.5")
    assert column[1]["costs-1.5"].markets == 200  #: 200 seeded worlds, refused at the frozen rate
    assert judge.faults(rung, column) == []
    thin = judge_rung_costs.paid(judge.market(0, judge_rung_costs.COSTED["costs-1.5"]))
    assert thin.times < 2 and thin.doubled <= 0  #: shown beside it: costs could rise under twice
    assert (
        judge_rung_costs.paid(make(0, Plant(None))).times == 0
    ), "no edge: the gain is gone before costs"
    seen: list[object] = []
    real = judge_costs.read

    def single(
        closes: NDArray[np.int64], weights: NDArray[np.int64], capital: int, costs: judge_book.Costs
    ) -> judge_costs.Read:
        seen.append(costs)
        got = real(closes, weights, capital, costs)
        return judge_costs.Read(got.gain, got.gain, got.times)  #: only the single costs

    monkeypatch.setattr(judge_costs, "read", single)
    few = (column[0], {w: judge.Answer(a.passes, a.rate, 4) for w, a in column[1].items()})
    assert judge.faults(rung, few) == ["costs: costs-1.5 must refuse 0.97"], "caught"
    assert seen[0] == judge_book.Costs(), "the desk's one schedule, no other broker's"


def test_an_edge_of_three_times_its_costs_passes_over_many_planted_worlds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(judge, "OWNER", SHIPPED)
    rung, column = _only("costs-3")
    assert column[1]["costs-3"].markets == 200
    assert judge.faults(rung, column) == []
    three = judge_rung_costs.paid(judge.market(0, judge_rung_costs.COSTED["costs-3"]))
    assert three.times > 2 and three.doubled > 0  #: costs could rise three times, shown beside it


def test_a_rung_broken_on_purpose_is_caught_by_the_night_and_its_seed_is_red_again_alone(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A night draws new seeds a day, names each wrong answer with its seed, lives it again from
    that seed alone, says how far a stopped night got and never reads a night of nothing green."""
    monkeypatch.setattr(judge, "OWNER", SHIPPED)
    rung, _ = _only("costs-1.5")
    one = rung._replace(asked={w: judge_rung_costs.COSTED[w] for w in judge_rung_costs.COSTED})
    day = judge.seeds_of(date(2026, 12, 14), 2)
    assert not set(day) & set(judge.seeds_of(date(2026, 12, 15), 2)), "a new night, new seeds"
    good = judge.night((one,), day)
    assert good.green and good.judged == good.planned == 4
    assert good.tally["costs"]["costs-1.5"] == (2, 2)
    broken = one._replace(judge=_yes)  #: passes the thin edge it must refuse
    caught = judge.night((broken,), day)
    assert not caught.green and {w.world for w in caught.wrong} == {"costs-1.5"}
    named = caught.wrong[0]
    assert named.seed in day and f"again costs costs-1.5 {named.seed}" in judge.tell(caught)
    assert not judge.again((broken,), named), "red again by itself, from its seed alone"
    assert judge.again((one,), named), "and right once the rung is mended"
    part = judge.night((one,), day, stop=lambda: True)
    assert (part.judged, part.planned, part.green) == (0, 4, False)
    empty = judge.night((), day)
    assert not empty.green and "NOT GREEN (nothing to judge)" in judge.tell(empty)
    with pytest.raises(ValueError, match="no rung named"):
        judge.again((), named)


def _sign(world: World) -> tuple[judge_book.Book, float, int]:
    book, trades = judge_rung_luck.sign_book(world)
    return book, 0.0, trades


def test_no_edge_hardly_ever_passes_and_a_true_one_does_at_its_fixed_rate(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """PF33 cash is no edge, its own rate taken off; PF34 a book that never moves is nothing to
    judge, passed by no one; PF35 under two trades is neither passed nor failed. Over 200 worlds of
    ten years: no edge passes in at most 2 and reaches 2 in at most 10; a yearly Sharpe of 1.0
    passes in 80 to 120 (about 100, fixed before the rung); with the widening taken out, days that
    move together are caught passing."""
    monkeypatch.setattr(judge, "OWNER", SHIPPED)
    mark = dict(judge_rung_luck.LUCK.marks)["mark"]
    assert judge.faults(judge_rung_luck.LUCK, judge.DOOR_COLUMNS["luck"]) == []
    for seeds in (range(200), range(1000, 1200)):  #: and seeds the choice of line never saw
        got = {
            name: [judge_luck.read(*_sign(judge.market(s, plant)), mark) for s in seeds]
            for name, plant in judge_rung_luck.LUCKY.items()
        }
        none, edge = ([g.figure for g in v if isinstance(g, judge_luck.Read)] for v in got.values())
        assert len(none) == len(edge) == 200
        assert sum(f >= mark for f in none) <= 2 and sum(f >= 2 for f in none) <= 10
        assert 80 <= sum(f >= mark for f in edge) <= 120
    flat = judge_book.Book((), np.full(2520, 0.0001))
    assert isinstance(judge_luck.read(flat, 0.0, 9, mark), judge_luck.Nothing), "PF34"
    rich = judge_book.Book((), np.random.default_rng(1).standard_normal(2520) * 0.001 + 0.0001)
    assert judge_rung_luck.stands(rich, 5, {"mark": mark})
    assert not judge_rung_luck.stands(rich, 1, {"mark": mark})
    rng = np.random.default_rng(3)
    echo = []
    for _ in range(200):
        x = rng.standard_normal(2520) * 0.01
        for t in range(1, 2520):
            x[t] += 0.5 * x[t - 1]
        echo.append(judge_book.Book((), x))
    assert sum(judge_rung_luck.stands(b, 9, {"mark": mark}) for b in echo) <= 2
    monkeypatch.setattr(judge_luck, "_widening", lambda _: 1.0)
    widened = sum(judge_rung_luck.stands(b, 9, {"mark": mark}) for b in echo)
    assert widened > 2, "widening out: caught"


def _figure(book: judge_book.Book, cash: float, trades: int, mark: float) -> float:
    got = judge_luck.read(book, cash, trades, mark)
    assert isinstance(got, judge_luck.Read)
    return got.figure


def test_longer_histories_pass_more_often_and_ten_copies_tripled_swings_and_cash_change_nothing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """At the one mark, a yearly Sharpe of 1.0 over sixteen years passes in 145 to 175 of 200 worlds
    (about 160) and 0.7 over twenty in 90 to 120 (about 100), bands fixed before asked; ten copies
    of a line read as that line, swings three times the size read the same, and cash's own rate
    left in is caught."""
    monkeypatch.setattr(judge, "OWNER", SHIPPED)
    mark = dict(judge_rung_luck.LUCK.marks)["mark"]
    for seeds in (range(200), range(1000, 1200)):
        for plant, low, high in ((Plant(1.0, years=16), 145, 175), (Plant(0.7), 90, 120)):
            got = [_figure(*_sign(judge.market(s, plant)), mark) for s in seeds]
            assert low <= sum(f >= mark for f in got) <= high
    ten = Plant(1.0, years=10)
    for seed in range(20):
        book, cash, trades = _sign(judge.market(seed, ten))
        one = _figure(book, cash, trades, mark)
        line = judge.market(seed, ten).returns[-1]
        copies = np.tile(line, (10, 1))
        pool = judge_book.Book((), (np.sign(copies[:, :-1]) * copies[:, 1:]).mean(axis=0))
        assert abs(_figure(pool, cash, trades, mark) - one) <= 0.01 * abs(one)
        wide = _sign(judge.market(seed, replace(ten, swings=3.0)))
        assert abs(_figure(*wide, mark) - one) <= 1e-9 * abs(one)
        paid = judge_book.Book((), book.returns + 0.0002)
        assert abs(_figure(paid, 0.0002, trades, mark) - one) <= 1e-9 * abs(one)
        assert _figure(paid, 0.0, trades, mark) > one * 1.05, "cash left in: caught"


def test_the_mark_rises_with_each_rule_tried_never_a_line_or_a_fold_and_a_sharpe_of_three_is_stopped(  # noqa: E501 - the check is named by the card
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """PF36 a cell charged as a try left nothing able to pass; PF37 a line, fold or window is never
    a try, a repeat counts once; PF38 a changed setting is one more. A figure of 3.2 passes alone
    and not beside 100 rules (3.29); a planted yearly Sharpe of 3 is stopped, ten copies of a 1.0
    are not, 20 of 20; with the count ignored on purpose, the rise is caught."""
    base = judge_tries.Try("r", (("n", 20),))
    folds = [replace(base, line=f"L{i}", fold=i, window=f"w{i}") for i in range(50)]
    assert judge_tries.count([base, base, *folds]) == 1, "PF36, PF37"
    assert judge_tries.count([base, judge_tries.Try("r", (("n", 21),))]) == 2, "PF38"
    rules = [judge_tries.Try("r", (("n", n),)) for n in range(100)]
    rng = np.random.default_rng(5)
    days = rng.standard_normal(2520)
    book = judge_book.Book((), (days - days.mean()) / days.std() * 0.001 + 0.000066)
    figure = _figure(book, 0.0, 9, 3.16)
    assert 3.16 < figure < 3.29 and not judge_rung_luck.too_good(book)
    marks = {"mark": 3.16}
    assert judge_rung_luck.stands(book, 9, marks)
    assert judge_rung_luck.stands(book, 9, marks, [base, *folds])
    assert not judge_rung_luck.stands(book, 9, marks, rules)
    monkeypatch.setattr(judge_tries, "count", lambda _: 1)
    assert judge_rung_luck.stands(book, 9, marks, rules), "count ignored: caught"
    monkeypatch.undo()
    great = judge_book.Book((), (days - days.mean()) / days.std() * 0.001 + 0.00019)
    assert judge_rung_luck.too_good(great) and not judge_rung_luck.stands(great, 9, marks)
    for seed in range(20):
        ten = np.tile(judge.market(seed, Plant(1.0, years=10)).returns[-1], (10, 1))
        pool = judge_book.Book((), (np.sign(ten[:, :-1]) * ten[:, 1:]).mean(axis=0))
        assert not judge_rung_luck.too_good(pool)


def test_an_edge_that_died_five_years_ago_is_refused_and_a_living_one_is_not(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """PF39 a day held over New Year counts in one year only, nothing sold on 31 December; PF40 a
    book that ends mid-year leaves that year a part, never whole; PF41 a true edge is never failed
    for too few years: four whole years are too short to say, refused, and a true 1.0 passes in 180
    of 200. Rates fixed before the rung: an edge turned to -0.7 five years ago refused in 40 of 50,
    no edge passing in 75 to 115 of 200 (a weak rung, the row says so); reading every year, the
    dead edge is caught passing."""
    monkeypatch.setattr(judge, "OWNER", SHIPPED)
    marks, column = judge.DOOR_COLUMNS["years"]
    worlds = {
        w: [judge.market(s, p) for s in range(column[w].markets)]
        for w, p in judge_rung_years.YEARLY.items()
    }
    passed = {
        w: sum(judge_rung_years.lasting(m, dict(marks)) for m in got) for w, got in worlds.items()
    }
    for w, a in column.items():
        right = passed[w] if a.passes else a.markets - passed[w]
        assert right >= a.rate * a.markets and a.passes == judge.must_pass("years", w), (w, passed)
    assert passed["years-none"] <= 115, "no edge passes about half, its floor the column's 75"
    book, _ = judge_rung_luck.sign_book(worlds["years-edge"][0])
    got = judge_years.read(book, dates(SESSIONS)[1:])
    assert sum(y.span.days for y in got.years) == len(book.returns) and got.whole == 20, "PF39"
    cut = judge_book.Book((), book.returns[: -YEAR // 2])
    assert not judge_years.read(cut, dates(SESSIONS)[1 : -YEAR // 2]).years[-1].whole, "PF40"
    said = judge.row("t", (judge_rung_years.YEARS_RUNG,), (judge_rung_years.YEARS_RUNG,), _yes)
    assert "years yes (floor 0.0, worst -2.0) [weak: no edge passes about half" in said
    monkeypatch.setattr(judge_years, "LAST_YEARS", 20)  #: every year read, on purpose
    caught = sum(judge_rung_years.lasting(m, dict(marks)) for m in worlds["dead"])
    assert caught > 10, "reading every year, the dead edge passes on its early years"


def test_the_years_rung_judges_a_book_on_the_dates_it_is_handed() -> None:
    """A book handed real session days with a part year at its start passes on them; a gap of
    three weeks in one year makes it a part, so the last five whole years are not each the year
    after the one before and the rung refuses; made-up days give the old answer."""
    marks = dict(judge.DOOR_COLUMNS["years"][0])
    days = tuple(d for n in range(2900) if (d := date(2014, 6, 2) + timedelta(n)).weekday() < 5)
    days = days[: days.index(date(2021, 12, 31)) + 1]
    noise = np.random.default_rng(7).standard_normal(len(days))
    book = judge_book.Book((), 0.0004 + 0.01 * noise)
    assert judge_rung_years.stands_years(book, days, marks)
    holed = tuple(d for d in days if not date(2019, 6, 1) <= d <= date(2019, 6, 25))
    drop = [days.index(d) for d in days if d not in holed]
    gap = judge_book.Book((), np.delete(book.returns, drop))
    assert not judge_rung_years.stands_years(gap, holed, marks)
    world = judge.market(0, judge_rung_years.YEARLY["years-edge"])
    sign, _ = judge_rung_luck.sign_book(world)
    want = judge_rung_years.stands_years(sign, dates(SESSIONS)[1:], marks)
    assert judge_rung_years.lasting(world, marks) == want


def test_a_setting_fitted_to_the_whole_history_is_refused_on_years_it_never_saw() -> None:
    """PF42 lines made to share one last day faulted every cell: every market's walk runs to its
    last session; PF43 the best lone setting won where its neighbours lost: the setting taken is
    the middle of the paid stretch; PF44 nothing chosen was told as a second proof: one setting is
    refused and the row says so; PF45 a few lucky late years made unseen years beat the seen: an
    edge paid only in the last two years is refused. Rates fixed beforehand on seeds 5000-5099 (no
    edge 0 of 100 passed, a true stretch 29): over 200 markets no edge passes in at most 2, a true
    stretch in 40 or more."""
    marks, column = judge.DOOR_COLUMNS["walk"]
    assert dict(marks)["mark"] == 3.16 and set(column) == {"none", "stretch"}
    for kind, a in column.items():
        half = a.markets // 2  #: the same rate over half the markets
        markets = [settings_market(s, kind) for s in range(half)]
        passed = sum(judge_rung_walk.fitted(m, dict(marks)) for m in markets)
        right = passed if a.passes else half - passed
        assert right >= a.rate * half, (kind, passed)
    stretch = [judge_rung_walk.walked(settings_market(s, "stretch")) for s in range(20)]
    taken = [st.setting for w in stretch for st in w.steps]
    assert all(w.steps[-1].name == "y19" for w in stretch), "PF42"
    near = np.mean([t in (4, 5, 6) for t in taken])
    assert near > 0.6 and taken.count(5) > taken.count(10), "PF43"
    plain = settings_market(3, "stretch")
    assert not judge_rung_walk.fitted(plain, dict(marks), (5,))
    assert "nothing was chosen" in judge_rung_walk.told((5,))
    assert judge_rung_walk.told(judge_rung_walk.SET) == "", "PF44"
    late = [settings_market(s, "none") for s in range(20)]
    for m in late:
        m.gains[3:6, -2 * YEAR :] += 0.15 / YEAR**0.5  #: three settings paid in the last two years
    assert sum(judge_rung_walk.fitted(m, dict(marks)) for m in late) <= 1, "PF45"


def test_a_setting_that_changes_half_way_is_told_apart_and_a_later_day_changes_nothing_chosen(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """PF46 a best setting that changes half-way is refused in at least 85 of 100 markets, a
    stretch that holds passes in 20 or more, and no edge passes in 1 at most (fixed beforehand on
    seeds 0-99); PF47 a day changed after a window's end changes no setting chosen for it or before
    it, and does for the next; made to choose on the very window it judges, on purpose, no edge
    passes in 5 or more."""
    marks = dict(judge_rung_walk.WALK_MARKS)

    def pass_of(kind: str) -> int:
        return sum(judge_rung_walk.fitted(settings_market(s, kind), marks) for s in range(100))

    assert 100 - pass_of("change") >= 85 and pass_of("stretch") >= 20 and pass_of("none") <= 1
    m = settings_market(1, "change")
    later = replace(m, gains=m.gains.copy())
    later.gains[2:5, 12 * YEAR : 13 * YEAR] += 0.01  #: settings 3 to 5 paid in year twelve alone

    def picked(mk: SettingsMarket) -> list[int]:
        return [s.setting for s in judge_rung_walk.walked(mk).steps]

    after = 13 - judge_rung_walk.OWN_YEARS  #: the walk's window for year thirteen
    assert picked(later)[:after] == picked(m)[:after], "PF47"
    assert picked(later)[after] != picked(m)[after], "PF47"
    monkeypatch.setattr(judge_walk, "_known", lambda c, w: c[: w.end])
    assert picked(later)[after - 1] != picked(m)[after - 1], "a window's own days change its own"
    monkeypatch.setattr(judge_walk, "_known", lambda c, w: c[w.start : w.end])
    assert pass_of("none") >= 5, "choosing on the window it judges is caught passing no edge"


def test_a_ride_on_the_market_and_holding_its_own_funds_are_refused_and_a_true_edge_passes() -> (
    None
):
    """Over 200 markets each (fresh seeds, not the pilot's) a strategy that only rides the market,
    one that only holds its own funds and a fund of twice the market are refused at the rates
    fixed beforehand, a true 1.0 with a link of 0.3 passes, and a line's rise or fall before it
    joins changes no answer."""
    column = judge.DOOR_COLUMNS["yardstick"][1]
    seeds = range(1000, 1200)
    got = {k: judge_rung_market.passes(k, seeds) for k in judge_rung_market.MARKET_KINDS}
    for kind, answer in column.items():
        share = got[kind] / answer.markets
        assert (share if answer.passes else 1 - share) >= answer.rate, (kind, got[kind])
    for kind in ("rides-up", "double-up"):
        raw = [judge_rung_market.planted(sd, kind)[0] for sd in seeds]
        luck = sum(judge_luck.stand(m.book[m.first :]) >= 2 for m in raw)
        assert luck >= 150 and got[kind] <= 10, ("PF47 PF48: it earns on its own book", kind)


def test_a_planted_strategy_with_no_edge_or_only_riding_the_market_is_refused_at_the_frozen_rates() -> (  # noqa: E501 - the card names this check
    None
):
    """Over 200 seeded worlds each, read from the whole ladder's final answer with a crash named in
    a held spell: no edge passes in at most 2 and reaches the paper trial in at most 10; one that
    only rides the market reaches the trial or better in at most 12; a silent rung is a fault."""
    first = 84 * 12 * 3 + 2
    crash = [judge_crash.Crash("planted", first, first + 30)]
    better = (judge_final.Verdict.PASSED, judge_final.Verdict.PAPER_TRIAL)
    makes = (("none", lambda s: planted_market(s, 0.0)), ("rides", judge_final.riding))
    got = {k: [judge_final.answer(make(s), crash, s) for s in range(200)] for k, make in makes}
    none, rides = ([g.verdict for g in v] for v in got.values())
    assert none.count(judge_final.Verdict.PASSED) <= 2
    assert sum(v in better for v in none) <= 10
    assert sum(v in better for v in rides) <= 12
    said = judge_final.asked(planted_market(0, 0.0), crash, 0.25)
    del said["walk"]
    with pytest.raises(judge_final.Silent, match="walk"):
        judge_final.final(judge_final.STRATEGY_RUNGS, said)


def test_a_rise_before_a_line_joins_changes_nothing() -> None:
    """PF46 in 20 markets of 20 a line's rise or fall before it joins leaves the market read the
    same to the last figure; with the days outside the judged ones let in, or the market's share
    left in, each is seen to be caught."""
    for seed in range(20):
        plain, join = judge_rung_market.planted(seed, "edge")
        for kind in ("edge-after-a-rise", "edge-after-a-fall"):
            moved, _ = judge_rung_market.planted(seed, kind)
            got = judge_rung_market.judged(moved, join)
            assert got == judge_rung_market.judged(plain, join), ("PF46", seed, kind)
            assert got != judge_rung_market.judged(moved, 0), ("days let in", seed, kind)
            assert isinstance(got, judge_market.Read)
            left_in = judge_luck.stand(moved.book[moved.first :])
            assert left_in != got.after_market_errors, ("share left in", seed, kind)


def test_a_crash_past_the_limit_fails_at_every_size_and_one_never_traded_is_untested() -> None:
    """PF49 PF50 PF51 over 20 books at each of five sizes a crash costing 25% of the capital given
    fails, one costing 15% survives, and one that began before trading is untested; the limit is
    his 16 Nov 20%; the cost read against the size let in, on purpose, would pass a 25% crash."""
    ruling = "named crashes cost at most 20% of its capital (his 16 Nov)"
    assert judge_rung_crash.MOST_COST == 0.20 and ruling in Path("docs/DECISIONS.md").read_text()
    verdict = judge_rung_crash.Verdict
    crash = judge_rung_crash.crash_of
    rescued = 0

    def read(kind: str, seed: int, size: float) -> judge_rung_crash.Verdict:
        book = judge_rung_crash.planted(seed, kind, size)
        return judge_rung_crash.read(book, judge_rung_crash.CAPITAL_GIVEN, [crash(kind)])

    for size in (0.05, 0.25, 0.5, 0.75, 1.0):
        for seed in range(20):
            assert read("crash-25", seed, size) is verdict.FAILED, (size, seed)
            assert read("crash-15", seed, size) is verdict.SURVIVED, (size, seed)
            assert read("crash-untested", seed, size) is verdict.UNTESTED, (size, seed)
            book = judge_rung_crash.planted(seed, "crash-25", size)
            (fall,) = judge_crash.falls(
                book, judge_rung_crash.CAPITAL_GIVEN, [crash("crash-25")], 10, 25
            )
            assert isinstance(fall, judge_crash.Fall) and 0.24 < fall.share < 0.26
            let_in = int(judge_rung_crash.CAPITAL_GIVEN / size)
            rescued += judge_rung_crash.read(book, let_in, [crash("crash-25")]) is verdict.SURVIVED
    assert rescued >= 60, "the size let in loosens the limit, and this test sees it"
    for kind, answer in judge.DOOR_COLUMNS["crash"][1].items():
        got = judge_rung_crash.passes(kind, range(20), 0.5)
        assert (got == 20) is answer.passes and (got == 0) is not answer.passes, kind


def test_the_size_named_keeps_the_fall_inside_the_limit_ten_years_on() -> None:
    """PF52 PF53 PF54 sized on twenty years and lived ten more with the edge halved, a true yearly
    1.0 falls past 15% in at most 9 of 60 and is given a size (PF52); the size is set on the gain
    halved, never the measured (PF53); the gain is read at the size named (PF54); the limit is his
    4 Dec 15% below the high, and a true 1.0 passes where no edge never does."""
    assert judge_rung_survival.FALL_LIMIT == 0.15
    assert "at most 15% below the high" in Path("docs/DECISIONS.md").read_text(encoding="utf-8")
    broke = sized = 0
    for seed in range(60):
        world = make(seed, Plant(1.0, years=30))
        days = judge_rung_luck.sign_book(world)[0].returns
        sizing, lived = days[: 20 * YEAR], days[20 * YEAR :]
        got = judge_rung_survival.named(judge_book.Book((), sizing), seed)
        sized += got.size is not None
        run = judge_survival.calm(lived)[None, :] * (got.size or 0.0)
        broke += not judge_survival.stays_inside(run, 0.15, 1.0)
    assert sized == 60 and broke <= 9, (sized, broke)  #: the same 15% of fewer markets
    for mean, passed in ((0.00003, False), (0.0001, True)):
        book = judge_book.Book((), np.full(2 * YEAR, mean))
        assert judge_rung_survival.passes(book, 1) is passed, mean
    for kind, answer in judge.DOOR_COLUMNS["survival"][1].items():
        plant = judge_rung_survival.SURVIVAL[kind]
        n = sum(judge_rung_survival.survives(make(s, plant), s) for s in range(2000, 2010))
        assert (n >= 8) is answer.passes and (n == 0) is not answer.passes, kind


def test_tripled_swings_get_a_third_of_the_size_and_a_gain_not_halved_is_caught() -> None:
    """PF55 the size falls with the swings, and costs are read at the size named: tripled swings
    get about a third of the size in 20 of 20 books, the gain at it is the halved, never the
    measured, and a book whose costs hold at the full size and not at the size named is refused."""
    for seed in range(20):
        days = np.random.default_rng(seed).normal(0.0004, 0.005, 4000)
        wide = 0.0004 + 3 * (days - 0.0004)
        one = judge_rung_survival.named(judge_book.Book((), days), seed)
        three = judge_rung_survival.named(judge_book.Book((), wide), seed)
        assert one.size is not None and three.size is not None
        assert one.size / 3 - 0.1 <= three.size <= one.size / 3 + 0.1, seed
        assert one.gain < float(days.mean()) * one.size * YEAR, "the gain is halved, not measured"
    book = judge_book.Book((), np.random.default_rng(1).normal(0.0004, 0.005, 4000))
    got = judge_rung_survival.named(book, 1)
    assert got.size is not None and 0 < got.size < 1
    small = 10**5  # a thousand pounds: the floor binds hard at small sizes
    assert judge_rung_survival.floor_cost(got.size, 100, small) > 0.0
    assert judge_rung_survival.passes(book, 1) is True
    assert judge_rung_survival.passes(book, 1, 0, small) is True
    assert judge_rung_survival.passes(book, 1, 15, small) is True
    assert judge_rung_survival.passes(book, 1, 20, small) is False  # costs hold at full size only
    assert (
        judge_rung_survival.passes(book, 1, 17.9, small) is False
    )  # a part-trade a year counts: 17 would pass


def test_an_edit_to_one_rung_judges_only_that_rung_and_a_killed_pass_judges_nothing_twice(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Killed at three planted points and begun again, the table is the first run's and each answer
    was asked once in all (PF57 a killed run is never recorded clean; PF60 an answer that errored is
    asked again once, never kept); an edit to the years module asks years alone (PF55)."""
    day = date(2026, 12, 15)
    closes = np.arange(1, 41, dtype=np.int64).reshape(10, 4)
    rungs = tuple(
        Rung(n, (("mark", 1.0),), lambda _w, _m: True) for n in ("costs", "luck", "years")
    )
    asked: list[tuple[str, str]] = []

    def run(root: Path, kill_at: int | None = None) -> judge_board.Kept:
        def ask(name: str, rung: Rung) -> bool:
            if kill_at is not None and len(asked) == kill_at:
                raise KeyboardInterrupt(f"killed before answer {kill_at}")
            asked.append((name, rung.name))
            return rung.name != "luck"

        got = judge_board.remembered(Store(root), closes, (date(2026, 1, 1),), ask)
        return judge_board.extend({}, rungs, got, day)

    whole = run(tmp_path / "whole")
    total = len(asked)
    asked.clear()
    for kill in (1, 5, 10):
        with pytest.raises(KeyboardInterrupt):
            run(tmp_path / "cut", kill)
    assert run(tmp_path / "cut") == whole
    assert len(asked) == total == len(set(asked))  # nothing judged twice
    asked.clear()
    real = Path.read_text

    def edited(self: Path, *a: object, **k: object) -> str:
        return real(self, *a, **k) + ("#" if self.name == "judge_rung_years.py" else "")  # type: ignore[arg-type]

    monkeypatch.setattr(Path, "read_text", edited)
    assert run(tmp_path / "cut") == whole
    assert {rung for _, rung in asked} == {"years"}


def test_the_slow_judge_cases_share_one_built_ladder_and_each_still_shows_its_verdict() -> None:
    """A planted market's walk is built once however many slow cases ask it, and its verdict is
    the same each time."""
    BUILDS.clear()
    market = settings_market(7777, "stretch")
    first = judge_rung_walk.walked(market)
    again = judge_rung_walk.walked(settings_market(7777, "stretch"))
    assert first is again and len(BUILDS) == 1
    marks = dict(judge_rung_walk.WALK_MARKS)
    assert judge_rung_walk.fitted(market, marks) is judge_rung_walk.fitted(market, marks)
    assert len(BUILDS) == 1 and not judge_rung_walk.fitted(settings_market(7778, "none"), marks)
