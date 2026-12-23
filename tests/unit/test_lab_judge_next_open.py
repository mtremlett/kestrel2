"""A strategy whose card trades at the next open is judged at opens by every rung that prices its
holdings (RB-634)."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date, timedelta
from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest

from lab import (
    judge_board,
    judge_board_crash,
    judge_book,
    judge_final,
    judge_rates,
    judge_results,
    judge_rung_chance,
    judge_rung_costs,
    judge_rung_survival,
    judge_rung_walk,
    judge_strategies,
)
from lab.judge_book import FULL, How
from lab.judge_final import Said, Verdict, final
from lab.judge_holdings import Holdings
from lab.worlds import YEAR

NAME = "a next-open card"
DAYS = tuple(date(2000, 1, 3) + timedelta(n) for n in range(7 * YEAR))


@pytest.fixture
def at() -> Iterator[dict[str, Holdings]]:
    """One rule in and out every other week, its line rising a little each night and falling back
    through each day it buys on: rich at the close it decides on, poor at the open it trades at."""
    n = len(DAYS)
    rng = np.random.default_rng(0)
    line = np.rint(10_000 * np.exp(np.cumsum(0.004 * rng.standard_normal(n) + 0.0004)))
    closes = np.column_stack([line, 10_000 + np.arange(n) // 63]).astype(np.int64)
    decided = np.zeros(closes.shape, dtype=np.int64)
    decided[np.arange(n) % 10 < 5, 0] = FULL * 9 // 10
    opens = closes.copy()
    opens[1:, 0] = np.rint(closes[1:, 0] * np.where(np.arange(1, n) % 10 == 1, 1.01, 1.0))
    names = {"open": NAME, "close": "the same at closes"}
    judge_strategies.register(names["open"], closes, decided, how=How(fills=opens))
    kept = judge_strategies.REGISTERED[names["open"]]
    judge_strategies.register(names["close"], closes, decided)
    judge_strategies.REGISTERED[names["open"]] = kept
    yield {k: Holdings(name, closes, DAYS) for k, name in names.items()}
    judge_strategies.REGISTERED.clear()


def test_a_next_open_strategy_is_walked_at_its_opens(at: dict[str, Holdings]) -> None:
    """Dearer opens lower the walk's figure."""
    marks = dict(judge_rung_walk.WALK_MARKS)
    opened, closed = (judge_rung_walk.read(at[k], marks)[0] for k in ("open", "close"))
    assert opened is not None and closed is not None and opened < closed - 1


def test_costs_crash_and_chance_read_a_next_open_strategy_at_its_opens(
    at: dict[str, Holdings], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The costs rung and the kept figures price the opens, and chance pays the day it buys on from
    the open, the night it sells on to the open."""
    figures = judge_results.RUNG_FIGURES
    rungs = {r.name: dict(r.marks) for r in judge_board.BOARD_RUNGS}
    costs = {k: figures["costs"](h, rungs["costs"])[0] for k, h in at.items()}
    assert costs["open"] is not None and costs["close"] is not None
    assert costs["open"] < costs["close"]
    floor = {"floor": (costs["open"] + costs["close"]) / 2}
    assert judge_rung_costs.holdings(at["close"], floor)
    assert not judge_rung_costs.holdings(at["open"], floor)
    seen: list[object] = []
    real = judge_book.run

    def run(*a: Any, **k: Any) -> judge_book.Book:
        seen.append(k.get("how"))
        return real(*a, **k)

    monkeypatch.setattr(judge_book, "run", run)
    figures["crash"](at["open"], rungs["crash"])
    assert seen and all(how is not None for how in seen)
    assert judge_rung_chance.beaten(at["open"]) < judge_rung_chance.beaten(at["close"])


def test_chance_charges_the_very_first_buy_from_its_open_to_that_days_close() -> None:
    """Two rules alike but for the open of their first buy, twice that day's close in one: nothing
    else in the history says so, and the dear one beats fewer of its shuffles."""
    rng = np.random.default_rng(0)
    line = np.rint(10_000 * np.exp(np.cumsum(0.004 * rng.standard_normal(500))))
    closes = np.column_stack([line, np.full(500, 10_000)]).astype(np.int64)
    asked = np.zeros(closes.shape, dtype=np.int64)
    asked[np.arange(500) % 10 < 5, 0] = FULL * 9 // 10
    asked[:20] = 0
    dear = closes.copy()
    dear[21, 0] = 2 * closes[21, 0]  #: decided on day 20, the first; bought at the next open
    beat = []
    for fills in (closes, dear):
        judge_strategies.register(NAME, closes, asked, how=How(fills=fills))
        beat.append(judge_rung_chance.beaten(Holdings(NAME, closes, ())))
    judge_strategies.REGISTERED.clear()
    assert beat[1] < beat[0]


def test_chance_leaves_a_next_open_rule_held_throughout_at_one_weight_to_the_market_rung() -> None:
    """Never sold after its first open, no order of the days changes what it earns: every shuffle
    ties, as for the same rule at closes. The night before that open was not its own."""
    rng = np.random.default_rng(0)
    line = np.rint(10_000 * np.exp(np.cumsum(0.01 * rng.standard_normal(500) + 0.0005)))
    closes = np.column_stack([line, np.full(500, 10_000)]).astype(np.int64)
    opens = np.rint(closes * np.exp(0.004 * rng.standard_normal(closes.shape))).astype(np.int64)
    asked = np.zeros(closes.shape, dtype=np.int64)
    asked[20:, 0] = FULL * 9 // 10
    for how in (None, How(fills=opens)):
        judge_strategies.register(NAME, closes, asked, how=how)
        assert judge_rung_chance.beaten(Holdings(NAME, closes, ())) == 1.0
    judge_strategies.REGISTERED.clear()


def test_the_boards_own_crash_and_stress_cells_ask_a_strategy_as_it_trades(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The verdicts themselves, not the figures kept beside them: the crash cell at the strategy's
    own opens and after its own warm-up, and both cells over its whole history, though it is judged
    on a later part alone."""
    monkeypatch.setattr(
        judge_rung_survival, "named", lambda *_a, **_k: SimpleNamespace(size=None)
    )  #: full size
    days = judge_rates._days(25 * YEAR)
    crash = judge_board_crash.named(days, 1)[0]
    closes = np.column_stack([np.full(len(days), 10_000 + k) for k in range(2)]).astype(np.int64)
    asked = np.zeros(closes.shape, dtype=np.int64)
    for buy in (10, 30, 50):  #: in and out three times inside the first crash
        asked[crash.first + buy : crash.first + buy + 5, 0] = FULL * 9 // 10
    dear = closes.copy()
    for buy in (10, 30, 50):
        dear[crash.first + buy + 1, 0] = 20_000  #: bought at an open twice its close
    marks = {r.name: r for r in judge_board.BOARD_RUNGS}

    every = slice(None)

    def cell(rung: str, grid: Any = closes, at: slice = every, **trades: Any) -> bool:
        judge_strategies.register(NAME, grid[at], asked[at], days=days[at], **trades)
        return judge_board._asked(NAME, marks[rung], grid[at], days[at])

    assert cell("crash", warm=1) and not cell("crash", warm=1, how=How(fills=dear))
    assert cell("crash", warm=crash.first) and not cell(
        "crash", warm=crash.first + 1
    )  #: untested: a label (O742)
    fell = closes.copy()
    fell[crash.first + 12 :, 0] = 2500  #: three quarters lost in a night it held
    later = slice(crash.last + 1, None)
    for grid, survives in ((closes, True), (fell, False)):
        whole = judge_strategies.Decided(grid, asked, warm=1, days=days)
        assert cell("stress", grid, later, warm=1)
        assert cell("stress", grid, later, warm=1, whole=whole) is survives
        assert cell("crash", grid, later, warm=1, whole=whole) is survives
    judge_strategies.REGISTERED.clear()


GRID = np.full((5, 2), 10_000, dtype=np.int64)
FIVE = DAYS[:5]


@pytest.mark.parametrize(
    ("wrong", "said"),
    [
        ({"same_close": True, "how": How(fills=GRID)}, "decided at a close"),
        ({"how": How(fills=np.vstack([GRID, GRID]))}, "its fills are"),
        ({"decided": GRID[1:]}, "its decisions are"),
        ({"decided": GRID - 10_001}, "must be whole"),
        ({"how": How(fills=GRID + 0.5)}, "must be whole"),
        ({"warm": 0}, "decides after 0 sessions"),
        ({"days": FIVE[1:]}, "one a close, rising"),
        ({"days": FIVE[::-1]}, "one a close, rising"),
    ],
)
def test_a_strategy_and_its_whole_history_are_refused_unless_all_they_say_is_one_grid(
    wrong: dict[str, Any], said: str
) -> None:
    """A fill earlier than the decision it follows, opens of other days, or days that put a named
    crash on other sessions: refused of the rule, and of the whole history its falls are read on."""
    plain: dict[str, Any] = {"closes": GRID, "decided": np.zeros_like(GRID), "days": FIVE}
    with pytest.raises(ValueError, match=said):
        judge_strategies.register(NAME, **(plain | wrong))
    whole = judge_strategies.Decided(**(plain | wrong))
    with pytest.raises(ValueError, match=f"whole history: .*{said}"):
        judge_strategies.register(NAME, **plain, whole=whole)
    dated, bare = judge_strategies.Decided(**plain), judge_strategies.Decided(GRID, GRID * 0)
    for days, history in ((FIVE, bare), ((), dated)):  #: neither may leave its days unsaid
        with pytest.raises(ValueError, match="needs its sessions' own days"):
            judge_strategies.register(NAME, GRID, GRID * 0, days=days, whole=history)


@pytest.mark.parametrize(
    "other",
    [
        {"warm": 253},
        {"how": None},
        {"how": How(fills=GRID, fixed=True)},
        {"how": How(fills=GRID + 1)},
        {"how": None, "same_close": True},
        {"closes": GRID + 1},
        {"decided": GRID},
        {"days": tuple(day + timedelta(1) for day in FIVE)},
        {"whole": judge_strategies.Decided(GRID, GRID * 0)},
        {"closes": GRID[2:], "decided": GRID[2:] * 0, "how": How(fills=GRID[2:]), "days": FIVE[2:]},
    ],
)
def test_a_whole_history_that_is_not_the_same_rule_over_the_days_before_is_refused(
    other: dict[str, Any],
) -> None:
    """A crash is read on it: another warm-up, fill, close or span would answer for another rule,
    and one that stops short would hide a fall inside the judged days."""
    whole: dict[str, Any] = {"closes": GRID, "decided": GRID * 0, "how": How(fills=GRID)}
    whole |= {"warm": 4, "days": FIVE}
    later: dict[str, Any] = {"closes": GRID[2:], "decided": GRID[2:] * 0, "days": FIVE[2:]}
    later |= {"warm": 2, "how": How(fills=GRID[2:])}
    judge_strategies.register(NAME, **later, whole=judge_strategies.Decided(**whole))
    with pytest.raises(ValueError, match="decided on other days"):
        judge_board._asked(NAME, judge_board.BOARD_RUNGS[0], GRID[2:], FIVE[:3])
    if len(other.get("closes", GRID)) < len(GRID):
        later = whole
    with pytest.raises(ValueError, match="not the same rule"):
        judge_strategies.register(NAME, **later, whole=judge_strategies.Decided(**(whole | other)))
    judge_strategies.REGISTERED.clear()


def test_a_missing_fill_a_part_penny_close_and_one_of_the_four_are_never_registered() -> None:
    """A fill of nothing would be read as that day's close without a word."""
    fills = GRID.copy()
    fills[3, 1] = 0
    with pytest.raises(ValueError, match="no fill for line 1 on its day 3"):
        judge_strategies.register(NAME, GRID, GRID * 0, how=How(fills=fills))
    with pytest.raises(ValueError, match="whole pence"):
        judge_strategies.register(NAME, GRID * 0, GRID * 0)
    with pytest.raises(ValueError, match="one of the four"):
        judge_strategies.register("trend blend", GRID, GRID * 0)


def test_a_rule_that_trades_at_the_close_it_decides_on_holds_from_that_close() -> None:
    """Any other holds from the session after."""
    asked = np.zeros_like(GRID)
    asked[2, 0] = FULL
    for same, day in ((True, 2), (False, 3)):
        judge_strategies.register(NAME, GRID, asked, same_close=same)
        held = judge_strategies.held(NAME, GRID)
        assert np.flatnonzero(held[:, 0]).tolist() == [day]
    judge_strategies.REGISTERED.clear()


def test_a_crash_inside_a_strategys_own_warm_up_is_kept_as_untested() -> None:
    """On sessions holding every named crash the kept figure is a loss; with a warm-up that ends
    after the first of them there is no figure, as the board's own row says."""
    days = judge_rates._days(25 * YEAR)
    first = judge_board_crash.named(days, 1)[0].first
    closes = np.column_stack([np.full(len(days), 10_000 + k) for k in range(2)]).astype(np.int64)
    asked = np.zeros(closes.shape, dtype=np.int64)
    asked[:, 0] = FULL // 2
    marks = dict(judge_board_crash.BOARD_CRASH.marks)
    got = []
    for warm in (first, first + 1):
        judge_strategies.register(NAME, closes, asked, warm=warm)
        got.append(judge_results.RUNG_FIGURES["crash"](Holdings(NAME, closes, days), marks)[0])
    judge_strategies.REGISTERED.clear()
    assert got[0] is not None and got[1] is None


NAMES = tuple(r.name for r in judge_board.BOARD_RUNGS)


def _said(**over: Said) -> dict[str, Said]:
    yes = {n: Said(True) for n in NAMES} | {"luck": Said(True, 3.5, 3.16)}
    return yes | {"costs": Said(True, 1.0, 0.5), "survival": Said(True, 4.0, 3.0, 0.2)} | over


def test_a_market_rung_refusal_never_passes_for_real_money_however_high_its_kept_figure() -> None:
    """Its own funds or the 1% a year refuse beside a kept figure over 2: real money is shut. Paper
    takes it while it gains after doubled costs (O725)."""
    for rung in ("market",):  #: luck is a label (O742)
        got = final(NAMES, _said(**{rung: Said(False, 2.21, 3.16)}))
        assert got.verdict is Verdict.PAPER_TRIAL and got.refused == (rung,)


def test_the_planted_market_answer_asks_for_the_same_one_percent() -> None:
    """The final judge's own market question is the rung's: a ride's sure but worthless leftover."""
    assert not judge_final.market_of(judge_final.riding(185)).passed


def test_a_fixed_sum_in_an_account_that_has_doubled_is_paid_cash_on_the_idle_half() -> None:
    """The whole starting sum asked again once the account is twice it: half is idle and earns the
    cash fund's gain, though the ask still reads as all. Less that gain on the whole account, the
    flat line's days cost half of cash's gain, not all of it."""
    n, turn = 120, 60
    line = np.concatenate([np.linspace(100_000, 200_000, turn), np.full(n - turn, 200_000)])
    cash = 1_000_000 + 100 * np.arange(n)
    closes = np.column_stack([line, cash]).astype(np.int64)
    asked = np.zeros(closes.shape, dtype=np.int64)
    asked[: turn - 1, 0] = asked[turn + 4 :, 0] = FULL * 9 // 10
    judge_strategies.register(NAME, closes, asked, how=How(fixed=True))
    book = Holdings(NAME, closes, DAYS[:n]).own_book()[0]
    judge_strategies.REGISTERED.clear()
    gain = cash[1:] / cash[:-1] - 1
    late = slice(turn + 10, n)
    held = np.array(book.held)[late, 0] * line[late] / np.array(book.equity)[late]
    assert held.min() > 0.4 and held.max() < 0.6
    want = -held.mean() * gain[turn + 9 :].sum()
    assert book.returns[late].sum() == pytest.approx(want, rel=0.02)


def test_the_kept_crash_and_stress_figures_read_a_rows_whole_history_as_their_rungs_do() -> None:
    """A row judged on its last years alone, its line down 70% in five sessions of the 2008 crash
    before them: both kept figures say that fall, and agree with the board's own two answers."""
    days = judge_rates._days(25 * YEAR)
    crash = judge_board_crash.named(days, 1)[0]
    line = np.full(len(days), 10_000)
    line[crash.first + 5 :] = 3_000
    closes = np.column_stack([line, np.full(len(days), 10_000)]).astype(np.int64)
    asked = np.zeros(closes.shape, dtype=np.int64)
    asked[:, 0] = FULL * 9 // 10
    part = slice(crash.last + 100, None)
    whole = judge_strategies.Decided(closes, asked, warm=1, days=days)
    judge_strategies.register(NAME, closes[part], asked[part], warm=1, days=days[part], whole=whole)
    h = Holdings(NAME, closes[part], days[part])
    rungs = {r.name: r for r in judge_board.BOARD_RUNGS}
    for name, least in (("crash", 0.5), ("stress", 0.69)):
        figure, mark = judge_results.RUNG_FIGURES[name](h, dict(rungs[name].marks))
        assert figure is not None and mark is not None and figure > least
        assert (figure <= mark) == judge_board._asked(NAME, rungs[name], h.closes, h.days)
    judge_strategies.REGISTERED.clear()


def test_the_one_no_edge_market_a_scaled_walk_let_in_never_passes_for_real_money() -> None:
    """Seed 575, through the board's own hands: luck 2.43 and market 2.21 under their marks. With
    the walk not asked of a fixed rule, the market rung keeps it from real money."""
    got = judge_rates.answered("none", 575)
    judge_strategies.REGISTERED.clear()
    assert got.final is not None and "market" in got.final.refused
    assert got.final.verdict is not Verdict.PASSED and not got.said["luck"].passed
