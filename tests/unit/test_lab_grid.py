"""The fast grid engine against the desk's own: the same position after every bar, on the
golden series and on prices as long as the archive's, or a refusal, never a guess."""

from __future__ import annotations

import random
from collections import Counter
from collections.abc import Sequence
from dataclasses import replace
from datetime import timedelta
from decimal import Decimal

import pytest
from test_strategy import GOLDEN, START, _bars, _jumpy, _walk

from desk import strategy
from desk.store import Bar
from desk.strategy import Action
from lab import block_stops, grid, presets
from lab.block_stops import FixedStop, SupportTrail
from lab.presets import STOP_BLOCKS, Overlay

#: Either side of each rule's warm-up, and the middle of a walk.
CUTS = (0, 1, 2, 9, 10, 11, 19, 20, 21, 199, 200, 201, 777)
#: All the grid refuses on the golden series: a close exactly on a Supertrend band, which
#: the jumpy series were built to hold, from the cut that first shows it.
REFUSED = {("jumpy 10", "supertrend_10_3"): 5, ("jumpy 332", "supertrend_10_3"): 8}


def _desk(bars: Sequence[Bar]) -> dict[str, list[bool]]:
    """Each rule in the market or out of it after each bar, by the desk's own decisions."""
    states: dict[str, list[bool]] = {name: [] for name in strategy.STRATEGIES}
    for decision in strategy.decide({"X": bars}):
        was = states[decision.strategy][-1] if states[decision.strategy] else False
        now = {Action.BUY: True, Action.SELL: False}.get(decision.action, was)
        states[decision.strategy].append(now)
    return states


def _agree(bars: Sequence[Bar], label: str) -> Counter[str]:
    """The grid holds what the desk holds after every bar, on the series whole and cut
    short, wherever it answers. Returns how many of those each rule refused."""
    desk, refused = _desk(bars), Counter[str]()
    for cut in (*CUTS, len(bars)):
        prices = grid.prices(bars[:cut])
        for name, states in desk.items():
            try:
                found = grid.held(name, prices).tolist()
            except grid.TooClose:
                refused[name] += 1
                continue
            assert found == states[:cut], f"{name} on {label}, its first {cut} bars"
    return refused


def test_the_grid_holds_what_the_desk_holds_on_the_golden_series() -> None:
    refused: dict[tuple[str, str], int] = {}
    for series in GOLDEN:
        kind, seed = series.split()
        bars = _walk(int(seed), 1200) if kind == "walk" else _jumpy(int(seed))
        refused |= {(series, name): count for name, count in _agree(bars, series).items()}
    assert refused == REFUSED


def _archive(seed: int, days: int = 1500, calm: bool = False) -> tuple[Bar, ...]:
    """Prices as the free archive gives them: sixteen or seventeen digits.
    A calm one moves little, in a narrow range, between sudden jumps of up to a tenth."""
    rng = random.Random(seed)  # noqa: S311 - a repeatable test walk, not a secret
    close, drift, out = 100.0, 0.0, []
    for n in range(days):
        if n % 150 == 0 and not calm:
            drift = rng.choice((-0.002, 0.002))
        move = drift + rng.gauss(0, 0.004 if calm else 0.012)
        close *= 1 + move + (rng.uniform(-0.1, 0.1) if calm and rng.random() < 0.15 else 0)
        reach = 400 if calm else 50
        high, low = close * (1 + rng.random() / reach), close * (1 - rng.random() / reach)
        price, top, bottom = (Decimal(repr(value)) for value in (close, high, low))
        out.append(Bar(START + timedelta(n), price, top, bottom, price, 1000))
    return tuple(out)


def test_a_bar_that_would_enter_and_would_not_stay_turns_the_position_over() -> None:
    #: after a jump, the Supertrend's upper band can sit under its lower one: a close
    #: between them buys when out and sells when in. Seed 3 holds such a bar.
    assert not _agree(_archive(3, 400, calm=True), "calm 3")


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_it_holds_what_the_desk_holds_on_prices_as_long_as_the_archives(seed: int) -> None:
    bars = _archive(seed)
    assert not grid.prices(bars).whole, "these prices are too long to be whole numbers"
    assert not _agree(bars, f"archive {seed}")
    for name, states in _desk(bars).items():
        assert True in states and False in states[states.index(True) :], f"{name} never traded"


def _edge(seed: int) -> tuple[Bar, ...]:
    """Whole prices at an edge: runs of equal closes, then bars that move a step or none,
    at a level small, just under or just over where sums stop being exact (2**53 / 400)."""
    rng = random.Random(seed)  # noqa: S311 - a repeatable test walk, not a secret
    level = rng.choice((100, 2 * 10**13, 2 * 10**13 + 2 * 10**12, 10**13 * 3))
    close, out = level, list[tuple[int, int, int]]()
    while len(out) < 260:
        if rng.random() < 0.3:
            run = rng.randint(1, 12)
            out += [(close, close, close)] * min(run, 260 - len(out))
        close += rng.choice((-3, -1, 0, 0, 1, 2, 5)) * rng.choice((1, 1, 1000))
        out.append((close + rng.choice((0, 0, 1, 7)), close - rng.choice((0, 0, 1, 7)), close))
    return tuple(
        Bar(START + timedelta(n), Decimal(c), Decimal(h), Decimal(lo), Decimal(c), 1)
        for n, (h, lo, c) in enumerate(out)
    )


def test_on_flat_runs_and_huge_prices_the_grid_holds_what_the_desk_holds_or_refuses() -> None:
    refused = Counter[str]()
    for seed in range(40):
        refused += _agree(_edge(seed), f"edge {seed}")
    assert sum(refused.values()) > 0, "the draw never reached an edge the grid refuses"


def test_a_tie_between_whole_prices_is_called_exactly() -> None:
    #: the desk's own hand-worked ties: a close exactly on its 200-day average, on its
    #: 20-day average, on a 20-day high and on a 10-day low
    on_average = [100] * 200 + [150, 200, 250, 300, 350, 410, 410, 410, 410, 110]
    for closes in (on_average, [10] * 20 + [9, 9.5, 10.5], [10] * 20 + [10.5, 11, 9.5, 9.4]):
        assert set(_agree(_bars(closes), str(closes[-4:]))) <= {"supertrend_10_3"}


def test_a_tie_floating_point_cannot_call_is_refused_never_guessed() -> None:
    #: Wilder's smoothing is never exact. The Supertrend: the last day closes on its carried
    #: lower band (test_strategy); on its upper band of 106; a hundred thousand millionth
    #: over it; and day 9 closes on its own day's upper band, which decides its carrying
    flat = _bars([100] * 12, reach=1)
    own = (*flat[:9], replace(flat[9], close=Decimal(106)), *flat[10:])
    ends = ([110, 101.3], [106], [106.000000001])
    for bars in (*(_bars([100] * 10 + end, reach=1) for end in ends), own):
        with pytest.raises(grid.TooClose, match="too close"):
            grid.held("supertrend_10_3", grid.prices(bars))
    #: the RSI: a rise of 2 then a fall of 19 leave the loss exactly 19 times the gain
    with pytest.raises(grid.TooClose, match="too close"):
        grid.held("rsi2_pullback", grid.prices(_bars([100] * 200 + [102, 83])))
    #: and the blind review's find: days that move a thousand-millionth of the price, where
    #: a change is mostly rounding. The desk is out after the last; the grid had said in
    rng, step, tiny = random.Random(7), 100 * 10**15 + 12345, []  # noqa: S311 - as above
    for _ in range(230):
        step += rng.randint(2 * 10**8, 4 * 10**8) | 1
        tiny.append(Decimal(step).scaleb(-15))
    tiny.append(Decimal("100.000062510057111"))
    bars = tuple(Bar(START + timedelta(n), c, c + 1, c - 1, c, 1) for n, c in enumerate(tiny))
    assert _desk(bars)["rsi2_pullback"][-1] is False
    with pytest.raises(grid.TooClose, match="too close"):
        grid.held("rsi2_pullback", grid.prices(bars))
    #: flat days on their 20-day average, at prices whose sums are past what is held exactly
    long = Decimal("1.0000000000001")
    flat = tuple(
        replace(bar, high=bar.high * long, low=bar.low * long, close=bar.close * long)
        for bar in _bars([10] * 20 + [9, 9.5, 10.5])
    )
    with pytest.raises(grid.TooClose, match="too close"):
        grid.held("bollinger_pullback", grid.prices(flat))
    #: two prices that floating point reads as one
    near = _bars([1, 1])
    near = (near[0], replace(near[1], close=Decimal("1.00000000000000000001")))
    with pytest.raises(grid.TooClose, match="tell apart"):
        grid.prices(near)
    #: prices so long that the desk's own 28 digits cannot add them exactly: far apart, or
    #: (the second blind review's) small whole numbers of a step of 2**-60
    fine = Decimal(f"{5**60}E-60")
    for long in (Decimal("1E+27"), fine):
        with pytest.raises(grid.TooClose, match="too long"):
            grid.prices((near[0], replace(near[1], close=long)))
    #: and its other find: closes far outside their days' ranges, so that the Supertrend's
    #: lower band is the small difference of two large numbers. The desk stays in on the
    #: last day, a close of 500000004 over a band of 500000000.04; the grid had said out
    days = "6,6,5 8,4,62 6,4,61 9,5,27 8,2,36 2,1,79 8,4,90 9,2,39 1,1,87 7,5,71"
    rows = [[int(n) for n in day.split(",")] for day in days.split()]
    wild = [[10**16 + h * 10**6, 10**16 + lo * 10**6, 10**9 + c] for h, lo, c in rows]
    wild += [[10**16 + 3 * 10**7, 10**16 - 3 * 10**7, 5 * 10**16]]
    wild += [[10**16 + 5 * 10**7, 10**16 - 5 * 10**7, 10**9 + 7]]
    wild += [[47018568603106392, 47018568603106392, 10**9]]
    wild += [[47018568703106392, 47018568503106392, 500000004]]
    bars = tuple(
        Bar(START + timedelta(n), Decimal(c), Decimal(h), Decimal(lo), Decimal(c), 1)
        for n, (h, lo, c) in enumerate(wild)
    )
    assert _desk(bars)["supertrend_10_3"][-1] is True
    with pytest.raises(grid.TooClose, match="too close"):
        grid.held("supertrend_10_3", grid.prices(bars))


def test_his_fixed_three_per_cent_stop_on_the_grid_leaves_where_the_stop_block_leaves() -> None:
    """His fixed stop (3% under the buying close, fired on a close at or under it, read from
    the one home of his stops) laid over each of the five on whole arrays holds, after every
    bar, what the bar-by-bar walk of the lab's own stop block holds: in only while the rule
    would stay and the stop has not fired, back in only when the rule would enter again."""

    def walked(name: str, bars: tuple[Bar, ...], p: grid.Prices) -> list[bool]:
        enter, stay = grid.RULES[name](p)
        stop, holding, out = FixedStop(Decimal(STOP_BLOCKS[Overlay.FIXED][1]["pct"])), False, []
        for n, bar in enumerate(bars):
            fires = stop.see(bar, holding)
            holding = bool(stay[n]) and not fires if holding else bool(enter[n]) and stop.ready
            out.append(holding)
        return out

    fired = 0
    for seed in (1, 2, 3):
        bars = _walk(seed, 1200)
        p = grid.prices(bars)
        for name in grid.RULES:
            try:
                plain = grid.held(name, p).tolist()
            except grid.TooClose:
                continue
            found = grid.held(name, p, Overlay.FIXED).tolist()
            assert found == walked(name, bars, p), f"{name} on walk {seed}"
            fired += found != plain
    assert fired, "the stop never fired on any walk: the test proves nothing"


def test_his_five_bar_support_trail_on_the_grid_leaves_where_the_trail_block_leaves() -> None:
    """His support trail (the 5-bar low less 0.5%, raised and never lowered, fired on a close
    at or under it, read from the one home of his stops) laid over each of the five on whole
    arrays holds, after every bar, what the bar-by-bar walk of the lab's own trail block holds."""

    def walked(name: str, bars: tuple[Bar, ...], p: grid.Prices) -> list[bool]:
        enter, stay = grid.RULES[name](p)
        stop, holding, out = (
            SupportTrail(5, Decimal(str(STOP_BLOCKS[Overlay.SUPPORT_TRAIL][1]["pct"]))),
            False,
            [],
        )
        for n, bar in enumerate(bars):
            fires = stop.see(bar, holding)
            holding = bool(stay[n]) and not fires if holding else bool(enter[n]) and stop.ready
            out.append(holding)
        return out

    fired = 0
    for seed in (1, 2, 3):
        bars = _walk(seed, 1200)
        p = grid.prices(bars)
        for name in grid.RULES:
            try:
                plain = grid.held(name, p).tolist()
            except grid.TooClose:
                continue
            found = grid.held(name, p, Overlay.SUPPORT_TRAIL).tolist()
            assert found == walked(name, bars, p), f"{name} on walk {seed}"
            fired += found != plain
    assert fired, "the trail never fired on any walk: the test proves nothing"


def test_the_grid_hands_each_strategys_trades_as_the_desks_decisions_make_them() -> None:
    """Each strategy's trades from the grid are the desk's own buys and sales, bar for bar."""
    for seed in (1, 2, 3):
        bars = _walk(seed, 1200)
        desk: dict[str, list[tuple[int, int | None]]] = {n: [] for n in strategy.STRATEGIES}
        index: dict[str, int] = {n: -1 for n in strategy.STRATEGIES}
        for decision in strategy.decide({"X": bars}):
            name = decision.strategy
            index[name] += 1
            if decision.action is Action.BUY:
                desk[name].append((index[name], None))
            elif decision.action is Action.SELL and desk[name] and desk[name][-1][1] is None:
                desk[name][-1] = (desk[name][-1][0], index[name])
        assert any(desk.values()), f"walk {seed} made no trade"
        prices = grid.prices(bars)
        for name, trades in desk.items():
            try:
                found = grid.trades(grid.held(name, prices))
            except grid.TooClose:
                continue
            assert found == trades, f"{name} on walk {seed}"


def _ratchet_walk(name: str, bars: Sequence[Bar]) -> list[bool]:
    """The rule with his ATR ratchet laid over it, bar by bar: in, it stays while the rule
    stays and the lab's own ratchet block does not fire; out, it enters when the rule enters."""
    enter, stay = grid.RULES[name](grid.prices(bars))
    _, v = presets.STOP_BLOCKS[presets.Overlay.ATR_RATCHET]
    block = block_stops.AtrRatchet(int(v["n"]), Decimal(v["k"]), Decimal(v["step"]))
    holding, out = False, list[bool]()
    for n, bar in enumerate(bars):
        fires = block.see(bar, holding)
        holding = bool(stay[n]) and not fires if holding else bool(enter[n])
        out.append(holding)
    return out


def test_his_atr_ratchet_on_the_grid_leaves_where_the_ratchet_block_leaves() -> None:
    """Each of the five with his ATR ratchet (14, 2, 1, read from his stops' one home) holds,
    after every bar, what the lab's ratchet block walked bar by bar holds, on the walk whole
    and cut short; refused only where floating point cannot call it, never guessed."""
    stop, fired, answered = presets.Overlay.ATR_RATCHET, 0, 0
    for seed in (1, 2, 3):
        bars = _walk(seed, 1200)
        for name in grid.RULES:
            plain, walked = grid.held(name, grid.prices(bars)).tolist(), _ratchet_walk(name, bars)
            fired += sum(p and not w for p, w in zip(plain, walked, strict=True))
            for cut in (300, 777, len(bars)):
                try:
                    found = grid.held(name, grid.prices(bars[:cut]), stop).tolist()
                except grid.TooClose:
                    continue
                answered += 1
                assert found == walked[:cut], f"{name}, walk {seed}, its first {cut} bars"
    assert fired, "the ratchet never took a strategy out where it would have stayed"
    assert answered >= 12, f"the grid answered only {answered} of 45 ratchet cells"


def _swept_held(bars: Sequence[Bar], variant: str) -> list[bool]:
    """The rule in or out after each bar, by the desk's own decisions at the variant's setting."""
    name, rest = variant.rstrip("]").split("[")
    key, text = rest.split("=")
    value = next(v for v in strategy.SWEEPS[name][key] if str(v) == text)
    states: list[bool] = []
    for decision in strategy.decide({"X": bars}, {name: {key: value}}):
        if decision.strategy == name:
            was = states[-1] if states else False
            states.append({Action.BUY: True, Action.SELL: False}.get(decision.action, was))
    return states


def _swept_agree(rules: tuple[str, ...], everywhere: bool = True) -> None:
    variants = sorted(v for v in strategy.VARIANTS if v.split("[")[0] in rules)
    assert len(variants) == 8
    for variant in variants:
        traded = []
        for seed in (1, 2, 3):
            bars = _walk(seed, 1200)
            desk = _swept_held(bars, variant)
            for cut in (300, 777, len(bars)):
                found = grid.held(variant, grid.prices(bars[:cut])).tolist()
                assert found == desk[:cut], f"{variant} on walk {seed}, its first {cut} bars"
            traded.append(any(desk))
        assert all(traded) if everywhere else any(traded), f"{variant} traded on {traded}"


def test_the_grid_holds_what_the_desk_holds_at_every_setting_of_the_rsi_pullback_sweep() -> None:
    _swept_agree(("rsi2_pullback",), everywhere=False)


def test_the_grid_holds_what_the_desk_holds_at_every_setting_of_the_bollinger_and_supertrend_sweeps() -> (  # noqa: E501  # the card's named check
    None
):
    _swept_agree(("bollinger_pullback", "supertrend_10_3"))


def test_the_grid_holds_what_the_desk_holds_at_every_setting_of_the_breakout_and_trend_sweeps() -> (
    None
):
    _swept_agree(("breakout_20_10", "trend_50_200"))
    for refused in ("breakout_20_10[entry=16]", "rsi2_pullback[length=5]"):
        with pytest.raises(KeyError, match=refused.replace("[", r"\[")):
            grid.held(refused, grid.prices(_walk(1, 300)))


def test_a_price_the_widest_trend_sum_could_not_hold_exactly_is_not_whole() -> None:
    big = Decimal(int(grid.EXACT / 20000))  #: 1.5 times 2**53 over 30000, but under it over 15000
    bar = replace(_walk(1, 2)[0], high=big, low=big, close=big)
    assert not grid.prices([bar]).whole


def test_prices_too_long_for_exact_sums_are_refused_at_the_first_not_after_every_bar() -> None:
    """A shuffled history's closes run to 28 digits, so each was read whole, 9,300 prices, before
    it was refused: a fifth of each ladder test's time. No bar after the first long one is read."""
    long = replace(_bars([1])[0], close=Decimal(1) / 3)
    with pytest.raises(grid.TooClose, match="too long"):
        grid.prices([long, None])  # type: ignore[list-item]  # reading it would be an error
