"""The new ladder's door: no real prices while a planted answer is empty or wrong."""

from __future__ import annotations

import ast
import functools
import multiprocessing
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pytest
from books_once import books_once
from numpy.typing import NDArray
from proof_once import proof_stands

from lab import (
    judge,
    judge_board,
    judge_book,
    judge_costs,
    judge_crash,
    judge_final,
    judge_luck,
    judge_market,
    judge_rates,
    judge_rung_command,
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
#: the one rung that must refuse each
OWN: dict[str, str] = dict.fromkeys(("none", "ride", *BROKEN, *HISTORY, *MENDED), "follow")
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
_ANSWERED: judge.Finals = {  #: final answers at the frozen rates: a column case asks no strategy
    k: (judge_final.Final(_V.PASSED if k == "edge" else _V.REFUSED, (), None),) * 2
    for k in judge_final.SHORT_RATES
}
_HELD = judge.Run(_ANSWERED, ())


@functools.cache
def _shipped() -> tuple[judge.Run, float]:
    """The short run, each book run anew, and the seconds it really took."""
    began = time.perf_counter()  # clock: the limit the card sets
    return judge.whole(), time.perf_counter() - began  # clock: the limit the card sets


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
    assert judge.go((FOLLOW,), {"follow": RIGHT}, _real, lambda: _HELD) == "judged"
    assert CALLS == ["started"]


def test_the_door_shuts_on_a_broken_rung_or_a_missed_frozen_rate_in_the_final_answers_on_small_markets(  # noqa: E501 the card names it
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The door asks each planted strategy's final answer on the short markets: open on the shipped
    rungs; shut naming the walk when broken, a frozen rate missed or a kind unanswered."""
    CALLS.clear()
    books_once(monkeypatch)  #: here alone: the other case times the shipped run as it is
    run = judge.whole()
    shipped = run.finals
    assert judge.go((FOLLOW,), {"follow": RIGHT}, _real, lambda: run) == "judged"
    stricter = {**judge_final.SHORT_RATES, "edge": (len(judge_final.SHORT_SEEDS), 40)}
    assert "edge" in judge.missed(shipped, stricter)[0]
    assert judge.missed(shipped, {}) == [f"no frozen rate for {k}" for k in judge.SHORT_KINDS]
    books_once(monkeypatch)  #: never above: the shipped run is timed as it is
    monkeypatch.setattr(judge_final, "walk_of", lambda _: judge_final.Said(False))
    for finals, why in (
        (judge.whole, "edge .* refused most by walk"),
        (lambda: judge.Run({**shipped, "rides": ()}, ()), "no final answer for rides"),
        (lambda: judge.Run({**shipped, "flat": shipped["edge"]}, ()), "flat .* passed 3"),
    ):
        with pytest.raises(ValueError, match=why):
            judge.go((FOLLOW,), {"follow": RIGHT}, _real, finals)
    assert CALLS == ["started"]


def test_the_whole_ladder_gives_every_planted_world_its_known_answer_at_the_frozen_rates() -> None:
    """PF62 rungs proven alone passed nothing together, PF68 an answer took days: every kind of
    short market together is answered at its frozen rates inside two minutes. PF63 a run that judged
    nothing, PF64 a silent rung, PF66 one figure in every row: each a fault said aloud that shuts
    the door; PF65 a faulted kind leaves the others answered; PF67 each refusal stands beside a true
    0.7's chance; PF69 every figure told is counted from the answers."""
    run, took = _shipped()  #: timed on its one real run, whichever case asked first
    assert took < 120, "PF68"
    assert not run.faults and not judge.missed(run.finals) and len(run.finals) == 3, "PF62"
    rungs = judge_final.STRATEGY_RUNGS

    def ask(kind: str, seed: int) -> judge_final.Final:  #: rides: every rung silent (PF64)
        said = {n: judge_final.Said(kind == "edge" and seed < 3) for n in rungs if kind != "rides"}
        return judge_final.final(rungs, said)

    silent, nothing = judge.whole(range(4), ask), judge.whole(range(0))
    alike = judge.whole(range(4), lambda *_: judge_final.Final(_V.REFUSED, (), None))
    of, (passed, better) = judge_rates.PER_KIND, judge_rates.MEASURED["edge-0.7"]
    power = f" (a true 0.7 passes {passed} of {of} and reaches the trial {better} of {of} on 25-ye"
    assert judge.told(silent) == [
        f"flat: passed 0, trial or better 0, refused 4 of 4{power}ar markets)",
        f"edge: passed 3, trial or better 3, refused 1 of 4{power}ar markets)",
        f"FAULT {silent.faults[0]}",
    ], "PF65 PF67 PF69"
    assert alike.faults == ("one figure in every row: (0, 0, 4) for ['edge', 'flat', 'rides']",)
    assert nothing.faults == ("the run judged nothing",) and "Silent" in silent.faults[0], "PF63"
    CALLS.clear()
    for faulty, why in ((silent, "rides not answered"), (alike, "figure"), (nothing, "nothing")):
        with pytest.raises(ValueError, match=why):
            judge.go((FOLLOW,), {"follow": RIGHT}, _real, functools.partial(judge.Run, *faulty))
    assert not CALLS


def test_a_passed_strategys_daily_account_is_the_desks_own_to_the_penny() -> None:
    """PF75: a passed or on-trial strategy goes on only when the desk's own engine gives its daily
    account to the penny; a cost left out of either is named by its day, nothing sent."""
    closes = np.array([[10000, 20000] * 6, [20000] * 5 + [10000] * 7], dtype=np.int64).T.copy()
    weights, splits, sat = np.zeros_like(closes), np.ones_like(closes), np.ones_like(closes, bool)
    weights[1:8, 0], weights[2:11, 1], sat[3, 0], closes[3, 0], splits[5, 1] = 4000, 4000, 0, 1, 2
    final = [judge_final.Final(v, (), None) for v in _V]  #: line 0 shut on day 3, line 1 split
    got = [judge.sent_on(f, closes, weights, f.verdict.name.lower, sat, splits) for f in final]
    assert got == ["passed", "paper_trial", None, None]  #: refused, and unproven: sent nowhere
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
    #: every rung the ladder plans counts, written or not
    monkeypatch.setattr(judge, "OWNER", SHIPPED)
    whole = judge.show("t", (FOLLOW,), {"follow": RIGHT}, _yes)
    assert whole.endswith("no verdict yet")
    assert "rungs still to come" in whole and "12 rungs" in whole


def test_the_board_names_for_each_planted_market_the_one_rung_that_must_refuse_it() -> None:
    """PF04 a market refused by another rung is wrong; PF05 a rung refusing true edges is wrong."""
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
            got = judge_rung_command.read_units(world)
            named = [f"line-{refused[fault][0]}"] if fault in refused else []
            assert [x.line for x in got.left] == named
            both = got.count + judge_rung_command.read_histories(world).count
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

    seeing = Rung("seeing", MARKS, lambda world, _: bool(seen.__iadd__([len(world.prices)])))
    judge.board((seeing,), 1)
    assert seen[list(PLANTED).index("pence")] == 9, "the pence line is left out of the market"
    seen.clear()
    monkeypatch.setattr(
        judge_rung_command, "READER", lambda *_: None
    )  #: the reader left out on purpose
    judge.board((seeing,), 1)
    assert seen[list(PLANTED).index("pence")] == 10, "the pence market is seen to be caught"


def test_the_command_names_a_young_a_holed_and_a_wrongly_adjusted_line_and_judges_the_rest() -> (
    None
):
    """PF17 a line six months old is too young, the rest judged; PF18 five missing sessions are
    named, never filled; PF19 adjusted prices for a traded figure are refused; PF20 a market's own
    gap leaves no line out; PF21 a line left out holds back no other."""
    said = {"young": (3, "too young"), "missing": (5, "5 sessions missing"), "adjusted": (8, "")}
    for seed in range(20):
        for fault in (*HISTORY, *MENDED, "none"):
            plant = Plant(None, fault=None if fault == "none" else fault)
            got = judge_rung_command.read_histories(make(seed, plant))
            line, why = said.get(fault, (None, ""))
            assert [x.line for x in got.left] == ([] if line is None else [f"line-{line}"])
            assert len(got.fit) == 10 - got.count == len(judge.market(seed, plant).prices)
            if line is not None:
                assert why in got.left[0].why
    holes = judge_rung_command.read_histories(make(0, Plant(None, fault="missing"))).left[0].missing
    assert holes == tuple(f"s{10 * YEAR + i:05d}" for i in range(5))
    why = judge_rung_command.read_histories(make(0, Plant(None, fault="adjusted"))).left[0].why
    assert "adjusted prices offered for a figure from traded prices" in why


def _only(world: str) -> tuple[Rung, judge.Column]:
    """The costs rung asked of one planted world, and its column of the frozen answer."""
    marks, answers = judge.DOOR_COLUMNS["costs"]
    rung = judge_rung_costs.COSTS._replace(asked={world: judge_rung_costs.COSTED[world]})
    return rung, (marks, {world: answers[world]})


def test_an_edge_thinner_than_twice_its_costs_is_refused_over_many_planted_worlds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """PF30 costs are read at the desk's one schedule, doubled, never half; PF31 only that schedule
    prices the verdict, no other broker's; PF32 the answer is the whole book's mean gain with every
    cost doubled, shown with how many times costs could rise; three times its costs passes."""
    monkeypatch.setattr(judge, "OWNER", SHIPPED)  #: the owners as shipped, costs-1.5 its own
    rung, column = _only("costs-1.5")
    #: 200 seeded worlds, refused at the frozen rate, and 200 passed at theirs, below: one proof
    assert column[1]["costs-1.5"].markets == 200 and proof_stands(judge_rung_costs.COSTS)
    thin = judge_rung_costs.paid(judge.market(0, judge_rung_costs.COSTED["costs-1.5"]))
    assert thin.times < 2 and thin.doubled <= 0  #: shown beside it: costs could rise under twice
    assert judge_rung_costs.paid(make(0, Plant(None))).times == 0, "no edge: no gain before costs"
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
    monkeypatch.setattr(judge_costs, "read", real)  #: three times its costs passes, read as is
    assert _only("costs-3")[1][1]["costs-3"].markets == 200
    three = judge_rung_costs.paid(judge.market(0, judge_rung_costs.COSTED["costs-3"]))
    assert three.times > 2 and three.doubled > 0  #: costs could rise three times, shown beside it


def test_a_rung_broken_on_purpose_is_caught_by_the_night_and_its_seed_is_red_again_alone(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A night draws new seeds a day, names each wrong answer by seed, lives it again from that
    seed alone, says how far a stopped night got, never reads nothing as green."""
    monkeypatch.setattr(judge, "OWNER", SHIPPED)
    one = judge_rung_costs.COSTS._replace(asked=dict(judge_rung_costs.COSTED))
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
    judge; PF35 under two trades is neither passed nor failed. Of 200 ten-year worlds no edge
    passes in 2 at most, reaches 2 in 10; a yearly Sharpe of 1.0 passes in 80 to 120."""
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


def _copies(line: NDArray[np.float64]) -> judge_book.Book:
    """Ten copies of one line, pooled."""
    ten = np.tile(line, (10, 1))
    return judge_book.Book((), (np.sign(ten[:, :-1]) * ten[:, 1:]).mean(axis=0))


def test_longer_histories_pass_more_often_and_ten_copies_tripled_swings_and_cash_change_nothing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """At the one mark a Sharpe of 1.0 over sixteen years passes in 145 to 175 of 200 worlds, 0.7
    over twenty in 90 to 120; ten copies and tripled swings read the same, cash left in caught."""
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
        assert abs(_figure(_copies(line), cash, trades, mark) - one) <= 0.01 * abs(one)
        wide = _sign(judge.market(seed, replace(ten, swings=3.0)))
        assert abs(_figure(*wide, mark) - one) <= 1e-9 * abs(one)
        paid = judge_book.Book((), book.returns + 0.0002)
        assert abs(_figure(paid, 0.0002, trades, mark) - one) <= 1e-9 * abs(one)
        assert _figure(paid, 0.0, trades, mark) > one * 1.05, "cash left in: caught"


def test_the_mark_rises_with_each_rule_tried_never_a_line_or_a_fold_and_a_sharpe_of_three_is_stopped(  # noqa: E501 - the check is named by the card
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """PF36 a cell charged as a try left nothing able to pass; PF37 a line, fold or window is never
    a try, a repeat counts once; PF38 a changed setting is one more. A 3.2 passes alone, not beside
    100 rules; a yearly Sharpe of 3 is stopped, ten copies of a 1.0 are not."""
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
        line = judge.market(seed, Plant(1.0, years=10)).returns[-1]
        assert not judge_rung_luck.too_good(_copies(line))
    #: RB-1057: held 3 days in 100 at a Sharpe of 5 on them, under 1 with the days in cash
    on = np.random.default_rng(6).random(25 * 252) < 0.03
    rare = np.where(
        on, 0.01 * (np.random.default_rng(7).standard_normal(len(on)) + 5 / 252**0.5), 0
    )
    assert float(rare.mean() / rare.std()) * 252**0.5 < 1.5
    assert judge_rung_luck.paper_only(judge_book.Book((), rare))
    assert not judge_rung_luck.stands(judge_book.Book((), rare), 9, marks)
    for seed in range(40):  #: a true 1.0 held half its days is 1.4 on them, never stopped by chance
        book = planted_market(seed, 1.0).book
        assert not judge_rung_luck.too_good(book) and not judge_rung_luck.paper_only(book), seed


def test_an_edge_that_died_five_years_ago_is_refused_and_a_living_one_is_not(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """PF39 a day held over New Year counts in one year only; PF40 a book that ends mid-year leaves
    that year a part; PF41 a true edge is never failed for too few years: four whole years are
    refused, a true 1.0 passes in 180 of 200. An edge turned to -0.7 five years ago is refused in 40
    of 50, no edge passes in 75 to 115 of 200 (a weak rung)."""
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
    """Real session days with a part first year pass; a three-week gap makes one a part."""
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
    """PF42 every market's walk runs to its last session; PF43 the setting taken is the middle of
    the paid stretch, never the best lone one; PF44 one setting is refused and the row says so; PF45
    an edge paid only in the last two years is refused. Of 200 markets no edge passes in 2, a true
    stretch in 40 or more (each kind its own case, below)."""
    marks, column = judge.DOOR_COLUMNS["walk"]
    assert dict(marks)["mark"] == 3.16 and set(column) == {"settings-none", "settings-stretch"}
    stretch = [judge_rung_walk.walked(settings_market(s, "stretch")) for s in range(20)]
    taken = [st.setting for w in stretch for st in w.steps]
    assert all(w.steps[-1].name == "y19" for w in stretch), "PF42"
    near = np.mean([t in (4, 5, 6) for t in taken])
    assert near > 0.6 and taken.count(5) > taken.count(10), "PF43"
    assert not judge_rung_walk.fitted(settings_market(3, "stretch"), dict(marks), (5,))
    assert "nothing was chosen" in judge_rung_walk.told((5,))
    assert judge_rung_walk.told(judge_rung_walk.SET) == "", "PF44"
    late = [settings_market(s, "none") for s in range(20)]
    for m in late:
        m.gains[3:6, -2 * YEAR :] += 0.15 / YEAR**0.5  #: three settings paid in the last two years
    assert sum(judge_rung_walk.fitted(m, dict(marks)) for m in late) <= 1, "PF45"


def test_a_setting_that_changes_half_way_is_told_apart_and_a_later_day_changes_nothing_chosen(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """PF46 a best setting that changes half-way is refused in 85 of 100 markets or more, a stretch
    that holds passes in 20 or more, no edge in 1 at most; PF47 a day changed after a window's end
    changes no setting chosen for it or before it, and does for the next."""
    marks = dict(judge_rung_walk.WALK_MARKS)
    books_once(monkeypatch)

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
    """Over 200 fresh markets each, riding the market, holding only its own funds and a fund of
    twice the market are refused at the fixed rates, a true 1.0 passes."""
    column = judge.DOOR_COLUMNS["market"][1]
    seeds = range(1000, 1200)
    rung = judge_rung_market.STRATEGY_RUNG
    asked, marks = rung.asked or {}, dict(rung.marks)
    got = {k: sum(rung.judge(judge.lived(asked[k], s), marks) for s in seeds) for k in column}
    for kind, answer in column.items():
        share = got[kind] / answer.markets
        assert (share if answer.passes else 1 - share) >= answer.rate, (kind, got[kind])
    for kind in ("rides-up", "double-up"):
        raw = [judge_rung_market.planted(sd, kind)[0] for sd in seeds]
        luck = sum(judge_luck.stand(m.book[m.first :]) >= 2 for m in raw)
        assert luck >= 150 and got[f"strategy-{kind}"] <= 10, ("PF47 PF48: on its own book", kind)


def _no_edge(seed: int, crash: list[judge_crash.Crash]) -> judge_final.Verdict:
    """The final answer for one planted world with no edge, each of its books run once."""
    with pytest.MonkeyPatch.context() as patch:
        books_once(patch)
        return judge_final.answer(planted_market(seed, 0.0), crash, seed).verdict


def test_a_planted_strategy_with_no_edge_or_only_riding_the_market_is_refused_at_the_frozen_rates() -> (  # noqa: E501 - the card names this check
    None
):
    """Over 200 seeded worlds each, from the final answer with a crash in a held spell: no edge
    or a ride passes in at most 2; no edge reaches paper, where a gain after doubled costs is let in
    (O725), in 33, at most 44 with two spreads; a silent rung is a fault. The hundred are judged
    four side by side and counted here as one (RB-1049)."""
    first = 84 * 12 * 3 + 2
    crash = [judge_crash.Crash("planted", first, first + 30)]
    better = (judge_final.Verdict.PASSED, judge_final.Verdict.PAPER_TRIAL)
    with ProcessPoolExecutor(4, mp_context=multiprocessing.get_context("spawn")) as pool:
        none = list(pool.map(functools.partial(_no_edge, crash=crash), range(100)))
    assert len(none) == 100
    assert none.count(judge_final.Verdict.PASSED) <= 1
    assert sum(v in better for v in none) <= 22
    said = judge_final.asked(planted_market(0, 0.0), crash, 0.25)
    del said["walk"]
    with pytest.raises(judge_final.Silent, match="walk"):
        judge_final.final(judge_final.STRATEGY_RUNGS, said)


def test_the_second_hundred_seeds_of_no_edge_are_refused_at_the_same_rate() -> None:
    """The other half of the 200 above, its own test for the unit ceiling; each half holds half
    the limit, so both passing is never looser than the 200 at once; judged four side by side
    as the first hundred are (RB-1049)."""
    first = 84 * 12 * 3 + 2
    crash = [judge_crash.Crash("planted", first, first + 30)]
    better = (judge_final.Verdict.PASSED, judge_final.Verdict.PAPER_TRIAL)
    with ProcessPoolExecutor(4, mp_context=multiprocessing.get_context("spawn")) as pool:
        none = list(pool.map(functools.partial(_no_edge, crash=crash), range(100, 200)))
    assert len(none) == 100
    assert none.count(judge_final.Verdict.PASSED) <= 1
    assert sum(v in better for v in none) <= 22


def test_no_test_here_judges_a_hundred_planted_worlds_one_after_another() -> None:
    """RB-1049: a planted no-edge world takes about 0.66 s to judge whole, so a hundred of them
    in one process stood over a minute and, crowded on a shared machine, past the 200 s ceiling.
    No test of this file judges more than 25 planted worlds one after another in its own
    process; a larger count is handed to workers side by side, every seed and mark kept."""
    serial = []
    for comp in ast.walk(ast.parse(Path(__file__).read_text(encoding="utf-8"))):
        if not isinstance(comp, ast.ListComp | ast.GeneratorExp | ast.SetComp | ast.For):
            continue
        judged = any(
            isinstance(call, ast.Call)
            and ast.unparse(call.func) == "judge_final.answer"
            and call.args
            and isinstance(call.args[0], ast.Call)
            and ast.unparse(call.args[0].func) == "planted_market"
            for call in ast.walk(comp)
        )
        iters = [comp.iter] if isinstance(comp, ast.For) else [g.iter for g in comp.generators]
        for seeds in iters:
            if judged and isinstance(seeds, ast.Call) and ast.unparse(seeds.func) == "range":
                bounds = [ast.literal_eval(arg) for arg in seeds.args]
                count = bounds[0] if len(bounds) == 1 else bounds[1] - bounds[0]
                if count > 25:
                    serial.append((comp.lineno, count))
    assert not serial, f"planted worlds judged one after another, line and count: {serial}"


def test_a_planted_ride_of_the_market_is_refused_at_its_frozen_rate() -> None:
    """The rides' own half of the check above, its own test for the unit ceiling: 200 seeded."""
    first = 84 * 12 * 3 + 2
    crash = [judge_crash.Crash("planted", first, first + 30)]
    rides = [judge_final.answer(judge_final.riding(s), crash, s).verdict for s in range(200)]
    assert rides.count(judge_final.Verdict.PASSED) <= 2


def test_a_rise_before_a_line_joins_changes_nothing() -> None:
    """PF46 in 20 markets of 20 a line's rise or fall before it joins leaves the market read the
    same to the last figure; outside days let in, or the market's share left in, is caught."""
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
    """PF49 PF50 PF51 over 20 books at each of five sizes a crash costing 25% of the capital fails,
    15% survives, one that began before trading is untested; the limit is his 16 Nov 20%. No larger
    capital named rescues one: before RB-655 it did."""
    ruling = "named crashes cost at most 20% of its capital (his 16 Nov)"
    assert judge_rung_crash.MOST_COST == 0.20 and ruling in Path("docs/DECISIONS.md").read_text()
    verdict = judge_rung_crash.Verdict
    crash = judge_rung_crash.crash_of
    given = judge_rung_crash.CAPITAL_GIVEN
    rescued = 0

    def read(kind: str, seed: int, size: float) -> judge_rung_crash.Verdict:
        book = judge_rung_crash.planted(seed, kind, size)
        return judge_rung_crash.read(book, given, [crash(kind)])

    for size in (0.05, 0.25, 0.5, 0.75, 1.0):
        for seed in range(20):
            assert read("crash-25", seed, size) is verdict.FAILED, (size, seed)
            assert read("crash-15", seed, size) is verdict.SURVIVED, (size, seed)
            assert read("crash-untested", seed, size) is verdict.UNTESTED, (size, seed)
            book = judge_rung_crash.planted(seed, "crash-25", size)
            (fall,) = judge_crash.falls(book, given, [crash("crash-25")], 10, 25)
            assert isinstance(fall, judge_crash.Fall) and 0.24 < fall.share < 0.26
            let_in = int(given / size)
            rescued += (
                judge_rung_crash.read(book, let_in, [crash("crash-25")]) is not verdict.FAILED
            )
    assert rescued == 0, "a capital named larger than the account loosens nothing (RB-655)"
    for kind, answer in judge.DOOR_COLUMNS["crash"][1].items():
        got = judge_rung_crash.passes(kind, range(20), 0.5)
        assert (got == 20) is answer.passes and (got == 0) is not answer.passes, kind


def _sized_and_broke(seed: int) -> tuple[bool, bool]:
    """One planted thirty-year market sized on twenty years: sized, and did ten more break 15%?"""
    days = judge_rung_luck.sign_book(make(seed, Plant(1.0, years=30)))[0].returns
    sizing, lived = days[: 20 * YEAR], days[20 * YEAR :]
    got = judge_rung_survival.named(judge_book.Book((), sizing), seed)
    run = judge_survival.calm(lived)[None, :] * (got.size or 0.0)
    return got.size is not None, not judge_survival.stays_inside(run, 0.15, 1.0)


def test_the_size_named_keeps_the_fall_inside_the_limit_ten_years_on() -> None:
    """PF52 PF53 PF54 sized on twenty years and lived ten more with the edge halved, a true yearly
    1.0 falls past 15% in at most 30 of 200 and is given a size (PF52), set on the gain halved
    (PF53), read at the size named (PF54); the limit is his 4 Dec 15% below the high."""
    assert judge_rung_survival.FALL_LIMIT == 0.15
    assert "at most 15% below the high" in Path("docs/DECISIONS.md").read_text(encoding="utf-8")
    with ProcessPoolExecutor(4, mp_context=multiprocessing.get_context("spawn")) as pool:
        answers = list(pool.map(_sized_and_broke, range(200)))
    sized = sum(got for got, _ in answers)
    broke = sum(out for _, out in answers)
    assert len(answers) == sized == 200 and broke <= 30, (sized, broke)
    for mean, passed in ((0.00003, False), (0.0001, True)):
        book = judge_book.Book((), np.full(2 * YEAR, mean))
        assert judge_rung_survival.passes(book, 1) is passed, mean


def test_tripled_swings_get_a_third_of_the_size_and_a_gain_not_halved_is_caught() -> None:
    """PF55 costs read at the size named: tripled swings get a third of the size in 20 of 20."""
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
    for trades, passed in ((0, True), (15, True), (20, False), (17.9, False)):
        # 20: costs hold at full size only; 17.9 trades a year: 17 would pass
        assert judge_rung_survival.passes(book, 1, trades, small) is passed, trades


def test_an_edit_to_one_rung_judges_only_that_rung_and_a_killed_pass_judges_nothing_twice(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Killed three times and begun again, the table is the first run's, each answer asked once
    (PF57 a killed run never recorded clean; PF60 an errored answer asked once more, never kept);
    an edit to the years module asks years alone (PF55)."""
    day = date(2026, 12, 15)
    closes = np.arange(1, 41, dtype=np.int64).reshape(10, 4)
    rungs = tuple(Rung(n, (("mark", 1.0),), _yes) for n in ("costs", "luck", "years"))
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
    """A planted market's walk is built once however many slow cases ask, its verdict the same."""
    BUILDS.clear()
    market = settings_market(7777, "stretch")
    first = judge_rung_walk.walked(market)
    again = judge_rung_walk.walked(settings_market(7777, "stretch"))
    assert first is again and len(BUILDS) == 1
    marks = dict(judge_rung_walk.WALK_MARKS)
    assert judge_rung_walk.fitted(market, marks) is judge_rung_walk.fitted(market, marks)
    assert len(BUILDS) == 1 and not judge_rung_walk.fitted(settings_market(7778, "none"), marks)
