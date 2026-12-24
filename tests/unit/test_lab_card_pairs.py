"""Known answers for a daily rule that reads a second fund: g673's points its row's own cases, days
0 and 1 a bar, cannot say, each worked out by hand from the card."""

import tomllib
from dataclasses import replace
from decimal import Decimal
from typing import Any

import numpy as np
import pytest

from desk.store import Bar
from lab import card_pairs, card_rows
from lab.card_rows import CARDS, Row

BASE = [*[100, 100.5] * 62, 100]  #: the card's 125 days
RISE = [*BASE, 100.6, 101]  #: bought on day 127's signal, at day 128's open


def _raw() -> dict[str, Any]:
    """The row as its file writes it."""
    return tomllib.loads((CARDS / "g673.toml").read_text("utf-8"))


def _held(bars: list[Bar], against: list[float]) -> list[int]:
    """The days, counted from 1, after whose close the row is in from the next open."""
    pair = card_rows.one("g673").pair
    assert pair is not None
    closes = {bar.day: Decimal(str(c)) for bar, c in zip(bars, against, strict=True)}
    return [n for n, wish in enumerate(pair.wants(bars, closes).values(), 1) if wish]


def _opened(bar: Bar, at: float) -> Bar:
    """The bar opened elsewhere."""
    price = Decimal(str(at))
    return Bar(bar.day, price, max(price, bar.high), min(price, bar.low), bar.close, bar.volume)


def test_a_second_fund_that_rises_as_fast_leaves_no_lead_to_buy() -> None:
    """The card's case B: SHY up 0.05% a day, 1.005% in 20 days, over TLT's 1% on day 127."""
    tail = [101.1, 101, 100.8, 100.3, 99.8, 99.5]
    bars = card_pairs._made([*RISE, *tail])
    assert _held(bars, [80.0] * 133) == [127, 128, 129, 130, 131]
    assert _held(bars, [80 * 1.0005**n for n in range(133)]) == []


def test_a_lead_of_half_a_per_cent_is_enough_and_a_hair_less_is_not() -> None:
    """Day 107 closed at 100: 100.5 on day 127 is 0.5% over it, 100.49 is 0.49%."""
    for close, held in ((100.5, [127]), (100.49, [])):
        assert _held(card_pairs._made([*BASE, 100.5, close]), [80.0] * 127) == held


def test_the_trail_starts_at_the_price_paid_and_not_at_the_first_close() -> None:
    """Paid 103.8 at day 128's open, whose 3% trail is 100.686, that day's close of 100.6 sells,
    though it is the only one since; paid 103.7, whose trail is 100.589, or 101, it is held. Its
    lead over day 108's 100.5 is over nought."""
    bars = card_pairs._made([*RISE, 100.6])
    assert _held(bars, [80.0] * 128) == [127, 128]
    assert _held([*bars[:-1], _opened(bars[-1], 103.8)], [80.0] * 128) == [127]
    assert _held([*bars[:-1], _opened(bars[-1], 103.7)], [80.0] * 128) == [127, 128]


def test_a_sale_and_a_buy_signal_at_one_close_is_a_sale() -> None:
    """Day 157 is the 30th after the signal; the lead is over 0.5% and growing that day too (102.95
    is 1.209% over day 137's 101.72, the four days before from 1.18 to 1.19), and it is sold; day
    158, at the open of which it is sold, may buy again only by its own close."""
    rise = [100.5 + (0.5 if k % 2 == 0 else 0) + 0.06 * k for k in range(1, 32)]
    bars = card_pairs._made([*BASE, *(round(c, 2) for c in rise), 102.95, 102])
    assert _held(bars, [80.0] * 158) == list(range(127, 157))
    pair = card_rows.one("g673").pair
    assert pair is not None and pair._rsis([bar.close for bar in bars])[156] < 60


def test_the_house_rsi_starts_at_the_first_change() -> None:
    """100, 101, 100: 50 while no day has fallen; then an average gain of 13/14 over one of loss of
    1/14, 92.857, and never the 48.1 of averages started at nothing."""
    pair = card_rows.one("g673").pair
    assert pair is not None
    said = pair._rsis([Decimal(100), Decimal(101), Decimal(100)])
    assert said[:2] == [50, 50] and round(said[2], 3) == Decimal("92.857")


def test_a_day_the_second_fund_has_no_close_is_left_out_of_the_lead() -> None:
    """No buy and no sale is read off a lead not known; the other rules go on."""
    tail = [101.1, 101, 100.8, 100.3, 99.8, 99.5]
    bars = card_pairs._made([*RISE, *tail])
    pair = card_rows.one("g673").pair
    assert pair is not None
    closes = {bar.day: Decimal(80) for bar in bars}
    del closes[bars[131].day]  #: day 132, whose lead of -0.7% sells it
    assert pair.wants(bars, closes)[bars[131].day]
    assert not pair.wants(bars, closes)[bars[132].day]
    with pytest.raises(ValueError, match=f"g673: SHY has no bar on {bars[131].day}"):
        others = [bar for bar in bars if bar.day in closes]
        card_rows.one("g673").asked([bars, others], tuple(bar.day for bar in bars))


def test_a_later_day_of_either_fund_changes_no_earlier_answer() -> None:
    """Cut both a day at a time through a year that trades."""
    path = [100 + 4 * ((n * 7) % 11) / 11 + n / 60 for n in range(260)]
    bars = card_pairs._made([round(c, 2) for c in path])
    others = [replace(b, close=Decimal(80 + n % 3)) for n, b in enumerate(bars)]
    row, days = card_rows.one("g673"), tuple(bar.day for bar in bars)
    whole = row.asked([bars, others], days)
    assert whole.any() and whole.shape == (260, 1)
    for cut in range(100, 260):
        assert (row.asked([bars[:cut], others[:cut]], days[:cut]) == whole[:cut]).all()
    with pytest.raises(ValueError, match=f"TLT has no bar on {days[-1]}"):
        row.asked([bars[:-1], others], days)


@pytest.mark.parametrize(
    ("change", "why"),
    [
        ({"rule": "old_code"}, "old_code"),
        ({"fill": "same_close"}, "next_open"),
        ({"against": "TLT"}, "TLT"),
        ({"gate": {"all": []}}, "gate"),
        ({"cases": []}, "cases"),
    ],
)
def test_a_pairs_row_wrong_in_any_part_is_refused_by_name(change: dict[str, Any], why: str) -> None:
    """An unknown rule, another fill, the fund against itself, a part of another kind of row."""
    with pytest.raises(ValueError, match=f"g673: .*{why}"):
        Row.parse("g673", _raw() | change)
    for wrong in ({"n": 0}, {"n": "20"}, {"m": 1}):
        with pytest.raises(ValueError, match="g673"):
            Row.parse("g673", _raw() | {"params": _raw()["params"] | wrong})


def test_a_pairs_row_waits_for_its_120_bars_and_is_asked_by_bars_alone() -> None:
    """The board counts a crash untested until then; closes alone hold no opens."""
    row = card_rows.one("g673")
    assert row.warm == 120 and row.reads == ("TLT", "SHY") and row.lines == ("TLT",)
    with pytest.raises(ValueError, match="asked by its bars"):
        row.decide(np.ones((1, 2)), (card_pairs.FIRST,))
