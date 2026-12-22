"""His three stops, walked with the position: each exits on the bar worked out by hand."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest

from desk.store import Bar
from lab.block_base import Kind
from lab.block_stops import WALKED_STOPS
from lab.spec import Spec, SpecRule

D = Decimal
#: The fixed stop: bought at the close of 100, 3 per cent under is 97, met on the third held bar.
FIXED = [(101, 99, 100), (99, 97, 98), (98, 97, 97.5), (98, 96, 97)]
#: The support trail (5 days, 0.5 per cent): its level climbs 99.5, 100.495, 101.49; the floor
#: then falls to 100.495 (the low of 101), the level stays at 101.49, and a close there exits.
SUPPORT = [(c + 1, c - 1, c) for c in (101, 102, 103, 104, 105)] + [
    (107, 105, 106),
    (108, 106, 107),
    (102, 101, 101.6),
    (102, 101, 101.49),
]
#: The ATR ratchet (14, 2, 1): fifteen bars of a 2 range give an ATR of 2; bought at 100 the
#: stop is 96, the close of 102 steps it to 98, a close of 99 holds, a close of 98 exits (at 96
#: unstepped it would not).
RATCHET = [(101, 99, 100)] * 15 + [(103, 101, 102), (100, 98, 99), (99, 97, 98)]
#: A flat line has an ATR of 0: the stop sits at the buying close of 100 and never steps, so
#: a jump to 105 holds and a close of 99.5 exits (the walk once looped for ever here).
FLAT = [(100, 100, 100)] * 15 + [(106, 100, 105), (100, 99, 99.5)]
#: Moved once, then flat 100 bars: the ATR (2 days) decays to about 1E-30, under a ten-thousandth,
#: so it is 0 at the buy, as FLAT (the step count once overflowed the decimal context here).
DECAYED = [(101, 99, 100)] * 3 + [(100, 100, 100)] * 100 + [(106, 100, 105), (100, 99, 99.5)]


@pytest.mark.parametrize(
    ("name", "params", "bars", "bought", "answer"),
    [
        ("fixed_stop", {"pct": D(3)}, FIXED, 0, "0001"),
        ("support_trail", {"n": 5, "pct": D("0.5")}, SUPPORT, 4, "000000001"),
        ("atr_ratchet", {"n": 14, "k": D(2), "step": D(1)}, RATCHET, 14, "0" * 17 + "1"),
        ("atr_ratchet", {"n": 14, "k": D(2), "step": D(1)}, FLAT, 14, "0" * 16 + "1"),
        ("atr_ratchet", {"n": 2, "k": D(2), "step": D(1)}, DECAYED, 102, "0" * 104 + "1"),
    ],
)
def test_each_of_his_three_stops_exits_on_its_known_bar(
    name: str, params: dict[str, Decimal], bars: list[tuple[float, ...]], bought: int, answer: str
) -> None:
    assert WALKED_STOPS[name].kind is Kind.STOP
    stop = WALKED_STOPS[name].make(**params)
    fired = ""
    for n, (high, low, close) in enumerate(bars):
        c = D(str(close))
        bar = Bar(date(2020, 1, 1) + timedelta(n), c, D(str(high)), D(str(low)), c, 1000)
        fired += "1" if stop.see(bar, n > bought) else "0"
    assert fired == answer


@pytest.mark.parametrize(
    ("name", "params", "refused"),
    [
        ("fixed_stop", {"pct": 0}, "stop fixed_stop pct is 0, outside 0.1"),
        ("atr_ratchet", {"n": 14, "k": 0, "step": 1}, "stop atr_ratchet k is 0, outside 0.1"),
        ("support_trail", {"n": 5, "pct": 0}, None),
        ("atr_ratchet", {"n": 14, "k": 2, "step": 0}, None),
    ],
)
def test_a_stop_of_no_width_is_refused_and_a_stop_at_the_support_is_not(
    name: str, params: dict[str, int], refused: str | None
) -> None:
    """A stop at the buying close sells on the first flat close: a row sweeping it counts a
    trial that asks nothing (canon B6), so it is refused with its block and parameter named."""
    row = {
        **{"name": "a stop", "entry": "highest_high", "exit": "no_exit", "stop": name},
        **{"filter": "no_filter", "source": "his backtest spec, 29 Nov"},
        "params": {"entry": {"n": 3}, "exit": {}, "stop": params, "filter": {}},
        "cases": [{"bars": [[11, 9, 10]] * 3, "wants": [0, 0, 0]}],
    }
    if refused is None:
        assert Spec.parse(row).params["stop"] == params
    else:
        with pytest.raises(ValueError, match=refused):
            Spec.parse(row)


def test_percent_r_stops_three_mean_ranges_under_the_price_it_paid() -> None:
    """T4-33's own bars: ATR(10) on the signal day is 11 as a plain mean, the first of the ten days
    ranging 20 from the close before; bought at the next open, 100.2, the stop is 67.2. A close on
    it holds, and so does one under 67.4, where the signal's close would have put it; the ranges of
    the days held move nothing. Its own case never meets the stop and sells at 109.5."""
    stop = {"entry": {"n": 10, "pct": 5}, "exit": {"n": 10, "pct": 10}, "stop": {"n": 10, "k": 3}}
    row = {
        "name": "T4-33",
        "source": "its card",
        "entry": "close_near_range_low",
        "exit": "close_near_range_high",
        "stop": "stop_from_paid",
        "filter": "close_above_average",
        "params": stop | {"filter": {"n": 200}},
        "cases": [{"bars": [[1, 1, 1]], "wants": [0]}],
    }
    signal = [(105, 110, 100, 105)] * 9 + [(105, 110, 100, D("100.4"))]

    def held(warm: int, *after: tuple[object, ...]) -> list[bool]:
        warmed = [(warm, warm + D("0.5"), warm - D("0.5"), warm)] * 200
        rule, holding, said = SpecRule(Spec.parse(row)), False, []
        for n, bar in enumerate([*warmed, *signal, *after]):
            o, high, low, c = (D(str(x)) for x in bar)
            holding = rule.step(
                Bar(date(2020, 1, 1) + timedelta(n), o, high, low, c, 1000), holding
            )
            said.append(holding)
        assert not any(said[:209])
        return said[209:]

    paid = (D("100.2"), 104, 100, 102)
    assert held(90, paid, (102, 110, 102, D("109.5"))) == [True, True, False]
    assert held(120, paid) == [False, False]
    falls = [(70, 70, 60, D(close)) for close in ("67.3", "67.2", "67.19")]
    assert held(90, paid, *falls) == [True, True, True, True, False]


def test_nothing_is_bought_until_the_stop_from_the_price_paid_could_guard_it() -> None:
    """Three true ranges take four bars, the first having no close before it: a rule that would buy
    every close waits for the fourth, and the trade it then makes has its stop from its first day:
    ranges of 2 put it 2 under the 10 paid, so 8 holds and 7 is sold."""
    bars = [[11, 9, 10]] * 5 + [[10, 8, 8], [8, 7, 7]]
    row = {
        "name": "guarded",
        "source": "made up",
        "entry": "every_close",
        "exit": "no_exit",
        "stop": "stop_from_paid",
        "filter": "no_filter",
        "params": {"stop": {"n": 3, "k": 1}},
        "cases": [{"bars": bars, "wants": [0, 0, 0, 1, 1, 1, 0]}],
    }
    assert Spec.parse(row).stop == "stop_from_paid"
