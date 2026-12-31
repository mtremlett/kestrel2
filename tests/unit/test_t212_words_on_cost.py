"""What a stop loses or gains against what he paid is said wherever the stop is (his 31 Dec)."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from decimal import Decimal

from test_t212_words import AT, TODAY, _plan, _told

from desk.t212_dip import Gap
from desk.t212_one import One
from desk.t212_words import message, row

D = Decimal
FRESH = ("", "Price 3 min old.")


def _says(one: One, level: str, words: str) -> None:
    """The message and the table row both name the stop, and beside it what it makes on cost."""
    for said in (message(one, FRESH), row(one, FRESH)):
        lines = [x for x in said.split("\n") if f"top: {level}" in x or f"Stop {level}" in x]
        assert lines, said
        assert all(words in line for line in lines), f"{words!r} is not beside the stop: {said}"


def test_each_stop_he_is_told_says_what_it_loses_or_gains_on_what_he_paid() -> None:
    base = _told("100", ())
    # a made-up fund in pence: bought at 1,000p, opened at 1,090p, a normal dip of 17%
    held = replace(base.seen.held, shares=D(100), cost=D(10), unit="GBX")
    plan = replace(_plan(base), holding=held, r=D(2), tps=(D(12), D(14), D(16)), swing=D("8.5"))
    gap = Gap(TODAY, D(10), D("10.90"), D("10.90"))
    first = _told("10.90", (), held=held, plan=plan, gap=gap, dip=D("0.17"))
    assert first.mind.trails
    _says(first, "904.70p", "£95.30 under cost")
    later = _told("10.90", (), first.after(delivered=True), held=held, plan=plan, gap=gap,
                  dip=D("0.17"), at=AT + timedelta(minutes=3))  # fmt: skip
    _says(later, "904.70p", "£95.30 under cost")
    # a trailing stop over what he paid says what it gains: 130 less a tenth, on ten bought at 100
    high = Gap(TODAY, D(118), D(130), D(130))
    _says(_told("130", (), gap=high, dip=D("0.1")), "£117.00", "£170.00 over cost")
    # an agreed stop level with what he paid
    _says(_told("103", (), plan=replace(_plan(base), swing=D(100))), "£100.00", "at cost")
