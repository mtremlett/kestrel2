"""The instrument master: the frozen lines of the operator's rulings of 13 November."""

from __future__ import annotations

from collections import Counter
from datetime import date
from decimal import Decimal

import pytest

from desk.lines import (
    ADJUSTED,
    FUNDS,
    ISA_CITED,
    LINES,
    NO_TAX,
    NOTES,
    POLLED_LINES,
    REFERENCE,
    STAMP_DUTY,
    STUDIED,
    YARDSTICK,
    Line,
    require_traded,
    valid_isin,
)

#: Still in LINES only as price references (REFERENCE), never traded.
LEAVING = {"SPY", "QQQ"}
#: The four inverse lines (21 Nov 2026), whose ISA and retail facts nobody has recorded yet.
INVERSE = {"XSPS", "SUK1", "1MCS", "LQQS"}


def test_the_master_holds_the_twenty_of_the_ruling_and_the_four_inverse_lines_of_21_november() -> (
    None
):
    symbols = {line.symbol for line in LINES}
    assert len(symbols) == len(LINES) and "GLD" not in symbols
    assert symbols >= {"VUAG", "EQQQ", "IDTL"}
    twenty = Counter((ln.venue, ln.currency) for ln in LINES if ln.symbol not in LEAVING)
    #: the one London line in dollars is IDTL; the four inverse lines are London lines in pounds
    assert twenty == {("LSE", "GBP"): 16, ("LSE", "USD"): 1, ("US", "USD"): 7}
    leaving = {ln.symbol: ln.venue for ln in LINES if ln.symbol in LEAVING}
    assert leaving == dict.fromkeys(LEAVING, "US")


def test_every_line_says_whether_an_isa_can_hold_it_and_a_retail_customer_buy_it() -> None:
    flags = {line.symbol: (line.isa, line.retail) for line in LINES}
    refused = {s: held for s, held in flags.items() if held != (True, True)}
    #: a US fund has no UK papers; a bitcoin note a retail customer can buy and an ISA cannot
    assert refused == {
        **dict.fromkeys(LEAVING, (False, False)),
        "IB1T": (False, True),
        **dict.fromkeys(INVERSE, (None, None)),
    }
    unrecorded = Line("AAA", "US", "USD", 1)  #: nobody has recorded either: neither yes nor no
    assert unrecorded.isa is None and unrecorded.retail is None
    for isa, retail in ((1, True), (True, 0), ("yes", "yes")):
        with pytest.raises(ValueError, match="BBB: whether an ISA can hold it"):
            Line("BBB", "LSE", "GBP", 1, NO_TAX, isa, retail)  # type: ignore[arg-type]


def test_simply_holding_the_market_is_the_s_and_p_500_in_pounds_an_isa_can_hold() -> None:
    assert YARDSTICK in LINES and YARDSTICK.symbol == "VUAG"
    assert (YARDSTICK.venue, YARDSTICK.currency, YARDSTICK.leverage) == ("LSE", "GBP", 1)
    assert (YARDSTICK.isa, YARDSTICK.retail) == (True, True)


def test_leverage_is_a_fact_in_the_master_never_read_from_a_name() -> None:
    leveraged = {line.symbol: line.leverage for line in LINES if line.leverage != 1}
    assert leveraged == {"3LGO": 3, "2MU": 2, "5QQQ": 5, "LQQS": 3}


def test_a_line_on_a_venue_without_a_calendar_cannot_be_made() -> None:
    with pytest.raises(ValueError, match="NYSE"):
        Line("CCC", "NYSE", "USD", 1)


def test_a_suspension_can_be_recorded_only_on_a_day_its_venue_traded() -> None:
    assert Line("AAA", "US", "USD", 1, suspended=frozenset({date(2025, 11, 6)}))
    with pytest.raises(ValueError, match="2025-11-27"):
        Line("AAA", "US", "USD", 1, suspended=frozenset({date(2025, 11, 27)}))


def test_uk_tax_is_a_fact_on_the_line_and_each_of_the_london_lines_pays_none() -> None:
    london = (
        "3LGO 2MU SMGB IITU VHYG 5QQQ IB1T ISF VUSA SGLN VUAG EQQQ IDTL XSPS SUK1 1MCS LQQS".split()
    )
    taxes = {line.symbol: line.uk_tax for line in LINES if line.venue == "LSE"}
    assert taxes == dict.fromkeys(london, NO_TAX) and NO_TAX == 0
    assert {line.uk_tax for line in LINES} == {NO_TAX}, "a US line pays no UK tax"
    assert Line("BARC", "LSE", "GBP", 1, STAMP_DUTY).uk_tax == Decimal("0.005")
    assert Line("IHG", "LSE", "USD", 1, STAMP_DUTY).uk_tax == STAMP_DUTY  #: quoted in dollars


def test_every_london_line_has_its_confirmed_stamp_duty() -> None:
    london = [ln for ln in POLLED_LINES if ln.venue == "LSE"]
    kinds = {ln.symbol: "fund" if ln.symbol in FUNDS else "note" for ln in london}
    assert not FUNDS & NOTES and {*FUNDS, *NOTES} == set(kinds), "each London line has one kind"
    assert {ln.uk_tax for ln in london} == {NO_TAX}, "a fund or a note pays nil"
    assert len(london) == 24 and sum(k == "fund" for k in kinds.values()) == 12


def test_a_line_pays_nil_or_stamp_duty_and_only_a_london_line_can_pay_it() -> None:
    for tax in (Decimal("0.01"), Decimal("-0.005"), Decimal("0.5"), 0.005, 0):
        with pytest.raises(ValueError, match="BBB: no UK tax on a purchase is"):
            Line("BBB", "LSE", "GBP", 1, tax)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="AAA: a US line pays no UK tax"):
        Line("AAA", "US", "USD", 1, STAMP_DUTY)


def test_the_lines_record_what_a_second_source_confirmed() -> None:
    held = {line.symbol: line for line in LINES}
    assert held["5QQQ"].starts == date(2024, 8, 22)
    assert held["SGLN"].starts is None  #: its 2011 dollar bars are untraded: dropped
    moves = {sym: len(line.real_moves) for sym, line in held.items() if line.real_moves}
    assert moves == {"2MU": 4, "5QQQ": 2, "SGLN": 1, "AAPL": 1, "NVDA": 2, "AMD": 2}


def test_spy_and_qqq_are_read_as_reference_series_and_refused_as_traded_lines() -> None:
    assert {line.symbol for line in REFERENCE} == LEAVING
    traded = [require_traded(line) for line in LINES if line not in REFERENCE]
    assert traded and all(line.retail for line in traded if line.symbol not in INVERSE)
    assert all(line.retail is None for line in traded if line.symbol in INVERSE), "unrecorded"
    for line in LINES:
        if line.symbol in LEAVING:
            with pytest.raises(ValueError, match=f"{line.symbol}: a reference series"):
                require_traded(line)
        else:
            assert require_traded(line) is line
    assert [a.symbol for a in ADJUSTED] == [f"{r.symbol}-ADJUSTED" for r in REFERENCE]
    with pytest.raises(ValueError, match="SPY-ADJUSTED: a reference series"):
        require_traded(ADJUSTED[0])


def test_every_traded_line_has_an_isin_with_a_good_check_digit() -> None:
    traded = [ln for ln in LINES if ln not in REFERENCE]
    assert all(ln.isin and len(ln.isin) == 12 and valid_isin(ln.isin) for ln in traded)
    assert {ln.symbol: ln.isin for ln in LINES}["IDTL"] == "IE00BSKRJZ44"
    assert len({ln.isin for ln in LINES}) == len(LINES)
    assert not valid_isin("IE00BSKRJX21") and not valid_isin("IE00BSKRJX2")
    with pytest.raises(ValueError, match="check digit"):
        Line("X", "LSE", "GBP", 1, isin="IE00BSKRJX21")


def test_every_line_names_its_underlying_market_and_source_and_one_index_is_one_underlying() -> (
    None
):
    assert all(line.underlying and line.source for line in LINES)
    by_market: dict[str, set[str]] = {}
    for line in LINES:
        by_market.setdefault(line.underlying, set()).add(line.symbol)
    assert by_market["S&P 500"] == {"VUSA", "VUAG", "SPY", "XSPS"}
    assert by_market["NASDAQ 100"] == {"EQQQ", "QQQ", "5QQQ", "LQQS"}
    assert by_market["GOLD"] == {"3LGO", "SGLN"} and by_market["MU"] == {"MU", "2MU"}


def test_the_four_inverse_lines_are_london_funds_that_move_against_their_index() -> None:
    #: his words, Sat 21 Nov 2026: "add the 4 inverse lines for monday"; the paper broker lists
    #: each on LSEETF (read-only listing, 21 Nov); ISA and retail stay unrecorded until confirmed
    inverse = {ln.symbol: ln for ln in LINES if ln.symbol in INVERSE}
    facts = {s: (ln.isin, ln.leverage, ln.underlying) for s, ln in inverse.items()}
    assert facts == {
        "XSPS": ("LU0322251520", 1, "S&P 500"),
        "SUK1": ("IE00B94QKG22", 1, "FTSE 100"),
        "1MCS": ("IE00BBGBF313", 1, "FTSE 250"),
        "LQQS": ("IE00BLRPRJ20", 3, "NASDAQ 100"),
    }
    for line in inverse.values():
        assert (line.venue, line.currency, line.isa, line.retail) == ("LSE", "GBP", None, None)
        assert "inverse" in line.source.lower() or "short" in line.source.lower()


def test_his_ten_london_lines_are_studied_with_the_brokers_isin_and_never_traded() -> None:
    """His 12:4x, 29 Nov: ten London lines the broker lists in pounds, kept whole, never traded."""
    isins = {ln.symbol: ln.isin for ln in STUDIED}
    assert isins == {
        "AI3": "XS2779861751", "3SMH": "XS2399367502", "SOX4": "XS2779861082",
        "MUSK": "XS3388189477", "3NVD": "XS2820604770", "3AMD": "XS2337090422",
        "ICDU": "IE00B4MCHD36", "IUSU": "IE00B4KBBD01", "ICSU": "IE00B40B8R38",
        "IESU": "IE00B42NKQ00", "3ANT": "XS3556798455",
    }  # fmt: skip
    leverage = {ln.symbol: ln.leverage for ln in STUDIED if ln.leverage != 1}
    assert leverage == {"AI3": 3, "3SMH": 3, "SOX4": 4, "MUSK": 3, "3NVD": 3, "3AMD": 3, "3ANT": 3}
    assert {(ln.venue, ln.currency, ln.uk_tax) for ln in STUDIED} == {("LSE", "GBP", NO_TAX)}
    assert all(ln.underlying and ln.source for ln in STUDIED)
    assert {ln.symbol for ln in STUDIED}.isdisjoint(ln.symbol for ln in LINES), "never traded"
    named = {ln.symbol: ln.underlying for ln in (*LINES, *STUDIED)}
    assert named["3NVD"] == named["NVDA"] and named["3AMD"] == named["AMD"]
    assert named["MUSK"] == named["SPCX"] and named["3SMH"] == named["SMGB"]
    every = (*LINES, *STUDIED, *POLLED_LINES)
    assert len({ln.isin for ln in every}) == len(set(every)), "one ISIN, one line"
    assert set(STUDIED) <= set(POLLED_LINES), "the polled rounds keep their bars hot"
    assert {ln.symbol: ln.isa for ln in STUDIED if ln.isa} == dict.fromkeys(ISA_CITED, True)
    assert {ln.retail for ln in STUDIED} == {None}, "no issuer page says; named, never guessed"
    assert {ln.isa for ln in STUDIED if ln.symbol[0] == "I"} == {None}, "iShares pages are silent"


def test_an_inverse_line_states_its_factor_and_is_sized_by_its_magnitude() -> None:
    read = "IBKR contract details, read 4 Dec 2026: LS 3X S EXAMPLE ETP"
    plain = Line("INV", "LSE", "GBP", 3, stated=-3, cited=-3, source=read, underlying="EXAMPLE")
    assert plain.factor == -3 and plain.leverage == 3 and plain.inverse
    assert not LINES[0].inverse and LINES[0].factor == LINES[0].leverage
    for bad, cited, why in (
        (-3, -2, "factor -3 disagrees"),
        (-3, None, "factor -3 disagrees"),
        (0, 0, "factor 0 is 0"),
        (-6, -6, "factor -6 is 0"),
    ):
        with pytest.raises(ValueError, match="INV: " + why):
            Line("INV", "LSE", "GBP", abs(bad) or 1, stated=bad, cited=cited, source=read)
    with pytest.raises(ValueError, match="INV: source's factor -3 is not stated"):
        Line("INV", "LSE", "GBP", 3, cited=-3, source=read)
    with pytest.raises(ValueError, match="INV: factor -3 .* magnitude 2"):
        Line("INV", "LSE", "GBP", 2, stated=-3, cited=-3, source=read)
    with pytest.raises(ValueError, match="INV: factor -3 cites no source"):
        Line("INV", "LSE", "GBP", 3, stated=-3, cited=-3)
