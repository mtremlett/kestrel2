"""His three stops, walked with the position: each exits on the bar worked out by hand."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest

from desk.store import Bar
from lab.block_base import Kind
from lab.block_stops import WALKED_STOPS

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
