"""The stop a take-profit lifts to: one rule, kept with the plan, read by his account's watch."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from decimal import Decimal

import pytest
from test_t212_one import HELD, Told, _plan
from test_t212_track import ISIN, LINE, _bars, replace_high

from desk.t212_track import Holding, Plan, plan

D = Decimal


def test_the_plan_and_the_watch_of_his_account_lift_a_stop_by_one_rule(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """29 Dec: the watch let a stop stand under what he paid while the plan had it at his cost."""
    assert callable(getattr(Plan, "lift", None)), "the plan holds no rule for the watch to read"
    seen = _bars(lows={39: "92"})
    held = Holding(ISIN, "TK", D(200), D(100), seen[-1].day, "GBP")
    for high, lift in (("111", D(100)), ("121", D(108))):  # R is 8: past one take-profit, then two
        after = replace_high(replace(seen[0], day=seen[-1].day + timedelta(1), close=D(110)), high)
        made = plan(LINE, held, [*seen, after])
        assert made.stop == made.lift(made.reached) == lift, "the plan's stop is not its own lift"

    def looked() -> Decimal | None:
        t = Told((("97", 10),))
        t.look("102")
        t.look("105", plan=_plan("97", reached=1))
        return t.mind.stop if t.mind else None

    assert looked() == HELD.cost, "past its first take-profit the stop goes to what he paid"
    monkeypatch.setattr(Plan, "lift", lambda _self, _reached: D(102))
    assert looked() == D(102), "the watch lifts a stop by a copy of its own, not by the plan's"
