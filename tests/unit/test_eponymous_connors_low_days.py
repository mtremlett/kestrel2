"""Connors' rule of three low days in the bands is written once, as a catalogue row (RB-1208)."""

from pathlib import Path

from test_eponymous_connors import (
    test_percent_b_buys_after_three_low_days_and_sells_over_point_eight as _trades_as_before,
)

from desk import eponymous_connors


def test_the_low_days_rule_is_made_from_its_catalogue_row_and_trades_as_before() -> None:
    _trades_as_before()
    assert set(eponymous_connors.EPONYMOUS) == {"connors_rsi2"}, "the desk keeps a second copy"
    lines = Path(eponymous_connors.__file__).read_text(encoding="utf-8").splitlines()
    assert len(lines) <= 52  # 92 while the rule was written twice
