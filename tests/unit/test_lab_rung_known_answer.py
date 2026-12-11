"""The known-answer kit (the 21 Nov plan, R-RUNNER-496): a goal per rung and one overall, every
rung of the ladder's map holding a row of known answers that passes, read from the map as
`ladder.rungs_built` reads it, never a hand list. The rows are the plan's cases on fixture data
through the real ladder: a paid edge (0.68% a held bar, ten bars a trade, so one round trip's
costs are set against ten bars' gain) goes forward on every rung, at the desk's cost rates and
at twice them; a cost churner and noise are refused by the first rung (which stops a cell: no
later rung is heard), a rising line's random rider by costs, market and shuffle, one lucky year by
the folds; a line too thin alone is judged on its basket, not faulted; a look-ahead cheat is
refused by the future-blind check. Kit a and b on the breakout are in
`test_lab_ladder_known_answer.py`."""

from __future__ import annotations

import json
import math
import random
import shutil
from collections import Counter
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date, timedelta
from decimal import Decimal
from functools import cache
from pathlib import Path
from statistics import fmean
from typing import Any, ClassVar

import pytest
import test_lab_ladder_known_answer as crowds
import test_lab_spec_blind as blind
from test_lab_ladder import SPY, _door, calibrated_pot  # noqa: F401 - used by name
from test_lab_rung import _bars, _walk

from desk import orders, orders_parts
from desk.lines import LINES, Line
from desk.store import Bar
from desk.strategy import CLOSES, STRATEGIES, Declared, Rule, Timeframe
from lab import cell, ladder, ladder_map, ladder_table, rulebook, tape, verdict
from lab.cell import Cell
from lab.published import PUBLISHED
from lab.published_case import FIRST, Published, known
from lab.published_epon import EPONYMOUS_PUBLISHED
from lab.verdict_parts import goes

#: its worlds' figures were calibrated and pinned on POT, so it sizes on that, whatever the desk's
pytestmark = pytest.mark.usefixtures("calibrated_pot")
NAMES = "3LGO 2MU SMGB IITU VHYG 5QQQ ISF VUSA SGLN VUAG EQQQ IB1T AAPL TSLA NVDA AMD".split()
SIXTEEN = [next(line for line in LINES if line.symbol == name) for name in NAMES]
US = SIXTEEN[-4:]  #: the churner's lines, beside SPY
DAYS = 6200  #: 2010 to the end of 2026: the window's last five whole years (2021-25) are folded
LUCKY = 2023  #: case e's one year of profit
DART = 0.1  #: the drift-rider's chance a day of going in, or out
HOLD, GAIN = 10, 0.0068  #: case a: the bars a trade is held, and its line's gain on each of them
Rows = Sequence[Mapping[str, Any]]
BOOK = frozenset(rulebook.rules())  #: the book as the desk holds it, read before any plant
SIMULATED: Counter[tuple[str, int]] = Counter()  #: histories the engine ran, by case and rates


NOT_RUN = "NOT RUN"  #: a rung behind a first-rung FAIL (his 11 Dec): the cell stops at the first


@dataclass(frozen=True)
class Known:
    """One row of the kit: on every line of the case, the rung (a row key of the ladder's, or
    `answer`, the one rule over them) gives `want`, and its reason says `says`."""

    rung: int  #: its number in the ladder's map; 0 is the one answer, no rung's
    case: str
    key: str
    want: str
    why: str
    says: str = ""
    judged: int = 0  #: the lines that pass the first rung and so reach this one; 0: every line


KIT = (
    Known(0, "churner", "answer", "FAIL", "d: the cost churner is refused"),  #: at any rates
    Known(0, "lucky", "answer", "FAIL", "e: one lucky year is refused"),
    Known(0, "thin", "answer", "THIN", "f: a line too thin alone is THIN, never a fault"),
    Known(1, "thin", "first", "THIN", "f: too few trades to pass or to fail", "30 trades"),
    Known(2, "churner", "costs", NOT_RUN, "d: a gross edge under its costs"),
    Known(10, "lucky", "folds", "FAIL", "e: its worst year is not its lucky one", "2025", 14),
    Known(10, "thin", "folds", "PASS", "f: judged on the basket", "over 16 lines"),
    Known(0, "paid", "answer", "PASS", "a: the paid edge goes forward on every rung run"),
    Known(1, "paid", "first", "PASS", "237 trades of a planted edge are heard"),
    Known(1, "noise", "first", "FAIL", "b: noise after costs earns nothing"),
    Known(2, "paid", "costs", "PASS", "the edge holds to over twice its costs"),
    Known(3, "paid", "ci", "PASS", "the interval of the mean gain lies above nothing"),
    Known(4, "paid", "market", "PASS", "it earns beyond its market's moves", "SPY's moves"),
    Known(5, "paid", "regimes", "PASS", "it earns in both regime windows"),
    Known(6, "paid", "market", "PASS", "beyond its own line's moves", "its own line's"),
    Known(7, "paid", "deflated", "PASS", "its Sharpe survives the trials it was one of"),
    Known(8, "paid", "cpcv", "PASS", "chosen in-sample and kept out of it"),
    Known(9, "paid", "shuffle", "PASS", "the days in order earn more than shuffled", "shuffles"),
    Known(10, "paid", "folds", "PASS", "every one of the five years earns"),
    Known(11, "paid", "ci", "PASS", "the ci's PASS is held to the block bootstrap's"),
    Known(12, "paid basket", "retail", "PASS", "the basket beats holding its market"),
    Known(12, "noise basket", "retail", "FAIL", "a basket of noise does not"),
    Known(2, "drift", "costs", "FAIL", "a real gross edge, under twice its costs", "needs 2"),
    Known(9, "drift", "shuffle", "FAIL", "random entries on a rising line", "share among them"),
    Known(6, "drift", "market", "FAIL", "they earn only their own line's rise", "its own line's"),
    Known(13, "clone", "liquidity", "PASS", "a deep line takes under 1% of its day", "capacity"),
    Known(
        13,
        "one-share paid",
        "liquidity",
        "FAIL",
        "one share a day cannot take its trades",
        "volume on",
    ),
    Known(14, "clone", "fit", "FAIL", "a clone of the desk's breakout adds no new return", "FAIL:"),
    Known(14, "paid", "fit", "PASS", "the holder moves with none of the desk's five", "new:"),
    Known(15, "paid", "late", "FAIL", "its gain is given back after its sale", "a bar late"),
    Known(
        15, "crowd", "late", "PASS", "a crowd's spells last: still paid a bar late", "a bar late"
    ),
)


class Cheat:
    """Case c: in the market whenever TOMORROW's close is higher than today's."""

    def __init__(self, series: Sequence[Bar]) -> None:
        self._tomorrow = {a.day: b.close for a, b in zip(series, series[1:], strict=False)}

    def step(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002 - the Rule interface
        return self._tomorrow.get(bar.day, bar.close) > bar.close


class Churner:
    """In the market every other bar: case d, on a line with a tiny gross edge."""

    declared: ClassVar[Declared] = Declared(Timeframe.DAILY, None, LINES, CLOSES)

    def step(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002 - the Rule interface
        return not holding


class Holder:
    """In the market HOLD bars in every two HOLDs, by the calendar from the cases' first day:
    case a, on a line that pays it on each held bar."""

    declared: ClassVar[Declared] = Declared(Timeframe.DAILY, None, LINES, CLOSES)

    def step(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002 - the Rule interface
        return (bar.day - FIRST).days % (2 * HOLD) < HOLD


class Dart:
    """The drift-rider: in or out at random, a chance of a tenth a day, by the day's own seed.
    On a rising line it earns, and only what holding the line earns: no edge of its own."""

    declared: ClassVar[Declared] = Declared(Timeframe.DAILY, None, LINES, CLOSES)

    def step(self, bar: Bar, holding: bool) -> bool:
        return holding != _flip(bar.day)


def _flip(day: date) -> bool:
    return random.Random(day.toordinal()).random() < DART  # noqa: S311 - a repeatable coin


def _darts(days: int) -> tuple[tuple[int, int | None], ...]:
    """The drift-rider's known trades on `days` bars from the cases' first day, worked from
    its coin alone, never by running it."""
    out: list[tuple[int, int | None]] = []
    bought: int | None = None
    for n in (n for n in range(days) if _flip(FIRST + timedelta(n))):
        if bought is None:
            bought = n
        else:
            out.append((bought, n))
            bought = None
    return (*out, *([(bought, None)] if bought is not None else []))


def _rising(seed: int) -> tuple[Bar, ...]:
    """A line flat, then rising 0.11% a day under 0.2% of noise through the 2,400 days judged, 100
    to about 1,400: a holder at random is paid the rise, clear of chance at the first rung on every
    line (a first FAIL stops a cell, so no later rung would be heard), at a price the room buys."""
    rng, closes = random.Random(seed), [100.0]  # noqa: S311 - a repeatable test walk
    while len(closes) < DAYS:
        rise = 1.0011 if len(closes) >= DAYS - 2400 else 1.0
        closes.append(closes[-1] * (rise + rng.gauss(0, 0.002)))
    return _bars(closes)[-2400:]


def _drift(seed: int) -> tuple[Bar, ...]:
    """A line rising 0.03% a day under a little noise: a tiny gross edge for any holder."""
    rng, closes = random.Random(seed), [100.0]  # noqa: S311 - a repeatable test walk
    while len(closes) < DAYS:
        closes.append(closes[-1] * (1.0003 + rng.gauss(0, 0.002)))
    return _bars(closes)[-2400:]


def _paid(seed: int, gain: float = 0.0075, hold: int = 1, even: bool = False) -> tuple[Bar, ...]:
    """A line that pays whoever is in it `hold` bars in every two holds: from the open after
    each of those bars to the next it gains `gain`, and on the bar after the sale it gives the
    whole trade's gain back, under 5.5% of noise a day, pulled back towards 100. Case a's is the
    holder's (GAIN, HOLD): HOLD gains a trade for one round trip's costs, so its edge stands many
    times over them while its Sharpe, gain over noise, stays a real one; a bar late it misses the
    first gain and takes the give-back. `even`: the noise of each 400 bars' held days sums to
    nothing, so every line holds the edge planted, not its seed's luck. At a hold of one bar it
    is the churner's edge paid only on the next open (`test_lab_rung_late.py`)."""
    rng = random.Random(seed)  # noqa: S311 - a repeatable test walk
    noise = [rng.gauss(0, 0.055) for _ in range(4800)]
    phase = [(k - 1) % (2 * hold) for k in range(4800)]  #: of opens[k] to opens[k + 1]
    for block in range(0, 4800 if even else 0, 400):
        held = [k for k in range(block, block + 400) if phase[k] < hold]
        drawn = fmean(noise[k] for k in held)
        for k in held:
            noise[k] -= drawn
    opens = [100.0]
    for k in range(4800):
        tilt = gain if phase[k] < hold else -hold * gain if phase[k] == hold else 0.0
        pull = 0.05 * math.log(opens[-1] / 100)
        opens.append(opens[-1] * (1 + tilt + noise[k] - pull))
    out = []
    for k in range(4800):
        o, c = Decimal(f"{opens[k]:.2f}"), Decimal(f"{opens[k + 1]:.2f}")
        high, low = max(o, c) * Decimal("1.005"), min(o, c) * Decimal("0.995")
        out.append(Bar(FIRST + timedelta(k - 2220), o, high, low, c, 1))  #: in step with the rule
    return tuple(out)


def _held(seed: int) -> tuple[Bar, ...]:
    """Case a's line: the holder's planted edge, its seed's luck evened out."""
    return _paid(seed, GAIN, HOLD, even=True)


#: The desk's breakout copied under another name, not a subclass (which is its family, a
#: variant): a rule that only repeats one the book already trades.
Clone = type(
    "Clone",
    (),
    {
        k: v
        for k, v in vars(STRATEGIES["breakout_20_10"]).items()
        if k not in ("__dict__", "__weakref__", "__module__", "__qualname__")
    },
)


def _deep_as(bars: Sequence[Bar]) -> tuple[Bar, ...]:
    """The bars of a line trading a million shares a day, deep enough for any trade of the desk."""
    return tuple(replace(bar, volume=1_000_000) for bar in bars)


def _deep() -> Mapping[Line, Sequence[Bar]]:
    """The breakout's planted edge on the four US lines, each trading a million shares a day."""
    return {line: _deep_as(_walk(n, 0.012, 0.012, days=3100)) for n, line in enumerate(US, 1)}


def _lucky() -> Mapping[Line, Sequence[Bar]]:
    """A breakout that loses a little every year but one, and earns its whole profit there."""
    pushes = [0.05 if year == LUCKY else -0.003 for year in range(2010, 2027)]
    return {line: _walk(n, *pushes, days=365)[-2400:] for n, line in enumerate(SIXTEEN, 1)}


def _thin() -> Mapping[Line, Sequence[Bar]]:
    """The breakout's edge on sixteen lines, AMD holding only its last 2,000 days of it."""
    walks: dict[Line, Sequence[Bar]] = {
        line: _walk(n, 0.012, 0.012, days=DAYS // 2)[-2400:] for n, line in enumerate(SIXTEEN)
    }
    return walks | {US[-1]: walks[US[-1]][-2000:]}


def _noise() -> Mapping[Line, Sequence[Bar]]:
    """The breakout on sixteen walks with nothing planted."""
    return {line: _walk(n, 0, 0, days=DAYS // 2)[-2400:] for n, line in enumerate(SIXTEEN, 1)}


CASES: dict[str, tuple[str, Callable[[], Mapping[Line, Sequence[Bar]]]]] = {
    "paid": ("holder", lambda: {line: _deep_as(_held(n)) for n, line in enumerate(US, 1)}),
    "churner": ("churner", lambda: {line: _drift(n) for n, line in enumerate(US, 1)}),
    "lucky": ("breakout_20_10", _lucky),
    "thin": ("breakout_20_10", _thin),
    "noise": ("breakout_20_10", _noise),
    "drift": ("dart", lambda: {line: _rising(n) for n, line in enumerate(US, 1)}),
    "clone": ("clone", _deep),
    "one-share paid": ("holder", lambda: {line: _held(n) for n, line in enumerate(US, 1)}),
    "crowd": (
        "crowd",
        lambda: {line: crowds._crowds(n, crowds.RISE) for n, line in enumerate(US, 1)},
    ),
}


def plant(patch: pytest.MonkeyPatch) -> None:
    """The kit's planted rules in the book, each with its own known answers, so the ladder's
    door lets them in: the churner, the holder, the drift-rider, the clone and the crowd."""
    book: dict[str, type[Rule]] = {
        **rulebook.rules(),
        "churner": Churner,
        "holder": Holder,
        "dart": Dart,
        "clone": Clone,
    }
    patch.setattr(rulebook, "rules", lambda folder=None: book)  # noqa: ARG005
    churns = known("in on bars 0, 2 and 4", [10] * 5, ((0, 1), (2, 3), (4, None)))
    patch.setitem(EPONYMOUS_PUBLISHED, "churner", Published("the kit's churner", (churns,)))
    holds = known("in on bars 0 to 9 and 20 to 29", [10] * 32, ((0, HOLD), (2 * HOLD, 3 * HOLD)))
    patch.setitem(EPONYMOUS_PUBLISHED, "holder", Published("the kit's holder", (holds,)))
    darts = known("its coin's days", [10] * 60, _darts(60))
    patch.setitem(EPONYMOUS_PUBLISHED, "dart", Published("the kit's drift-rider", (darts,)))
    real = tape.code_of_rule  #: the test module is not under the code's root: keyed by name
    patch.setitem(EPONYMOUS_PUBLISHED, "clone", PUBLISHED["breakout_20_10"])
    named = {"churner": "planted", "holder": "planted", "clone": "planted", "dart": "dart"}
    patch.setattr(tape, "code_of_rule", lambda s: named.get(s) or real(s))
    crowds._plant(patch)  #: the crowd (`test_lab_ladder_known_answer.py`), the edge that lasts


def dearer(patch: pytest.MonkeyPatch, times: int) -> None:
    """The desk's cost rates `times` over, read from the orders' parts (their one home, A4),
    never copied, and set where the charge reads them too."""
    names = ("HALF_SPREAD", "SLIPPAGE")
    dear = {name: getattr(orders_parts, name) * times for name in names}
    for module in (orders, orders_parts):
        for name, rate in dear.items():
            patch.setattr(module, name, rate)


@pytest.fixture(scope="module")
def judged(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Callable[..., Rows]]:
    """Each case's rows from the real ladder, run once for the module at the desk's cost rates
    and once at each multiple of them asked: a basket case is its set's basket row, read with
    the retail rung (EASED); the churner is planted in the book with its own known answers, so
    the ladder's door lets it in."""
    with pytest.MonkeyPatch.context() as patch:
        plant(patch)
        homes: dict[tuple[str, int], Path] = {}

        @cache
        def rows(case: str, times: int) -> Rows:
            if times != 1:  #: a tape keeps trades, never money: the desk-rates run's are this one's
                rows(case, 1)
            with pytest.MonkeyPatch.context() as rates:
                dearer(rates, times)
                bare = cell.run  #: under the tapes: a call here is a history simulated

                def engine(*args: Any) -> cell.Record:
                    SIMULATED[case, times] += 1
                    return bare(*args)

                rates.setattr(cell, "run", engine)
                return judge(case, times)

        def judge(case: str, times: int) -> Rows:
            name, basket = case.removesuffix(" basket"), case.endswith(" basket")
            rule, make = CASES[name]
            walks = make()
            spy = _walk(99, 0, 0, days=DAYS // 2)
            door, pounds = _door(dict(walks) | {SPY: spy}), {bar.day: Decimal("0.8") for bar in spy}
            todo = [Cell(rule, line, ladder.START, ladder.END) for line in walks]
            patch.setattr(verdict, "EASED", basket or name == "drift")  #: as EPON runs it
            if basket:  #: the US lines, beside SPY: a proxied London line's US days are not ISF's
                walks = {line: bars for line, bars in walks.items() if line in US}
                todo = [Cell(rule, line, ladder.START, ladder.END) for line in walks]
                return ladder_table.baskets(door, pounds, todo, [rule], ladder.FIRST)
            home = homes[case, times] = tmp_path_factory.mktemp(name)
            if times != 1:
                tapes = Path(ladder.FOLDER, tape.FOLDER)
                shutil.copytree(homes[case, 1] / tapes, home / tapes)
            ladder.run(home, door, pounds, todo)
            lines = (home / "ladder" / "set1.jsonl").read_text().splitlines()
            got = [json.loads(line) for line in lines]
            return got[-1:] if name == "thin" else got  #: case f is AMD's row alone

        yield lambda case, times=1: rows(case, times)


def _failed(row: Known, rows: Rows) -> str:
    """Why the row's known answer is not given, or nothing when it is on every line."""
    if not rows or any("rungs" not in r for r in rows):
        return f"no judged row: {[r.get('error') or r.get('refused') for r in rows][:2]}"
    ran = [
        r
        for r in rows
        if row.want == NOT_RUN or r.get("unrun", {}).get(row.key) != verdict.FIRST_FAILED
    ]
    if len(ran) != (row.judged or len(rows)):
        return (
            f"{row.key}: {len(ran)} of {len(rows)} lines judged it, not {row.judged or len(rows)}"
        )
    for r in ran:
        stopped = (
            [NOT_RUN, ""]
            if r.get("unrun", {}).get(row.key) == verdict.FIRST_FAILED
            else ["absent", ""]
        )
        said = ["", ""] if row.key == "answer" else r["rungs"].get(row.key, stopped)
        got = r["answer"] if row.key == "answer" else said[0]
        if got != row.want or row.says not in said[1]:
            return f"{r['cell'][1]}: {row.key} {got}, not {row.want}: {said[1][:120]}"
    return ""


def _map() -> dict[int, str]:
    """The ladder's map of rungs, number to name, read from `lab/ladder_map.py` as `rungs_built`
    reads it (pattern 18: the registry, never a list kept here)."""
    rows = [line.strip() for line in ladder_map.rows()]
    return {int(r.split()[0]): r.split(":")[0] for r in rows}


def test_every_rung_of_the_map_has_a_known_answer_row_that_passes() -> None:
    """THE GOAL, per rung and overall: every rung the map registers holds a row of the kit, and
    every row passes, each its own test below (one case's judgement a call, never the kit's)."""
    rungs = _map()
    assert len(rungs) == ladder.rungs_built()[1], "the map read is not the ladder's"
    owed = [name for number, name in sorted(rungs.items()) if all(r.rung != number for r in KIT)]
    assert not owed, f"rungs with no known-answer row: {owed}"


@pytest.mark.parametrize("row", KIT, ids=lambda r: f"{r.rung}-{r.case}-{r.key}-{r.want}")
def test_each_case_gives_its_one_answer(judged: Callable[..., Rows], row: Known) -> None:
    """Each row of the kit, the one answer's and every rung's, on every line of its case."""
    assert not (why := _failed(row, judged(row.case))), why


def test_c_a_look_ahead_cheat_is_refused_by_the_future_blind_check() -> None:
    """The check every rule of the book passes (`test_lab_spec_blind.py`) refuses the cheat,
    and every rule the ladder can be handed is one it checks."""
    assert blind._blind(Cheat, blind._bars(), seed=3), "the cheat went unseen"
    assert set(blind.RULES) >= BOOK


def test_the_churners_edge_is_real_and_the_lucky_year_is_the_whole_profit(
    judged: Callable[..., Rows],
) -> None:
    """Case d's gross edge is not under nothing, only under its costs (at twice the rates too:
    the gate below); case e's whole history earns."""
    assert all(r["rungs"]["first"][0] == "FAIL" for r in judged("churner")), "stopped at the first"
    edges = [float(r["rungs"]["costs"][1].split()[4]) for r in judged("drift")]
    assert edges and all(0 < edge <= 2 for edge in edges), edges  #: gross edge, under its costs
    lucky = judged("lucky")
    assert all("above nothing" in r["rungs"]["first"][1] for r in lucky), "the whole is profit"


def test_the_paid_edge_goes_forward_on_every_line_and_no_settings_block_it(
    judged: Callable[..., Rows],
) -> None:
    """L17's gate: with plateau and reproduce judged, no rung is unrun on the planted edge, and
    a rule with no settings is NOT APPLICABLE for plateau, never blocked by it. On a line deep
    enough to take its trades its one rung short of going forward is the one-bar-late rung (E13),
    as its gain is given back the bar after its sale; on a line of one share a day liquidity
    (#2230) holds it too. The crowd goes forward (`test_lab_ladder_known_answer.py`)."""
    deep, thin = judged("paid"), judged("one-share paid")
    held = [
        {k for k, (a, _) in row["rungs"].items() if a != "PASS" and k not in verdict.GRADED}
        for row in [*deep, *thin]
    ]  #: a graded rung's mark is the scorecard's, never a hold
    assert all(row["unrun"] == {} and row["answer"] == "PASS" for row in [*deep, *thin])
    assert deep and thin and not any(goes(row) for row in [*deep, *thin])
    assert held == [{"late"}] * len(deep) + [{"liquidity", "late"}] * len(thin), held
    assert all(row["rungs"]["plateau"][1].startswith("NOT APPLICABLE") for row in [*deep, *thin])


def test_the_known_answers_hold_at_doubled_cost_rates(judged: Callable[..., Rows]) -> None:
    """One home per number (A4): at the desk's cost rates and at twice them, read from the
    orders' parts and never copied, the paid edge keeps every known answer, over twice its costs
    with a yearly Sharpe under the flag, and the cost churner is refused: by the ladder's
    answers, never a figure printed at one day's rates."""
    for times in (1, 2):
        rows = {case: judged(case, times) for case in ("paid", "churner")}
        mine = [row for row in KIT if row.case in rows]
        wrong = [f"{row.case}: {why}" for row in mine if (why := _failed(row, rows[row.case]))]
        assert not wrong, f"at {times} times the desk's rates: {wrong}"
        assert all(r["rungs"]["yearly"][0] == "PASS" for r in rows["paid"]), rows["paid"]
    assert judged("paid") != judged("paid", 2), "the doubled rates never reached the ladder"
    assert SIMULATED["paid", 1] > 0 and not SIMULATED["paid", 2], "a kept history run again"


def test_the_doubled_rates_run_simulates_no_history_again(judged: Callable[..., Rows]) -> None:
    """A tape is keyed by the rule's code, the engine's, the bars and the window, never the cost
    rates (`lab/tape.py`): the doubled run prices its case's kept tapes again and simulates none of
    the histories its desk-rates run did (the paid edge's shuffles too: the test above)."""
    judged("churner", 2)
    assert SIMULATED["churner", 1] > 0 and not SIMULATED["churner", 2], SIMULATED
