"""The instrument master: the frozen lines of the operator's rulings of 13 November."""

from __future__ import annotations

import ast
import re
import tomllib
from collections import Counter
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from desk import collector, intraday, lines
from desk.lines import (
    ADJUSTED,
    AWAITED,
    BOARD,
    BROKER_LISTINGS,
    FUNDS,
    IRISH_DUTY,
    ISA_CITED,
    LINES,
    NAMED_14_DEC,
    NO_TAX,
    NOTES,
    POLLED_LINES,
    REFERENCE,
    SHARE_DUTY,
    STAMP_DUTY,
    STUDIED,
    TRADED,
    UNKNOWN_TO_BROKER,
    WATCHED,
    YARDSTICK,
    Line,
    held,
    named_duty,
    untradable,
    valid_isin,
)

#: Still in LINES only as price references (REFERENCE), never traded.
LEAVING = {"SPY", "QQQ"}


def test_the_master_holds_the_twenty_of_the_ruling_thirteen_in_london_and_seven_in_the_us() -> None:
    symbols = {line.symbol for line in LINES}
    assert len(symbols) == len(LINES) and "GLD" not in symbols
    assert symbols >= {"VUAG", "EQQQ", "IDTL"}
    twenty = Counter((ln.venue, ln.currency) for ln in LINES if ln.symbol not in LEAVING)
    #: the one London line in dollars is IDTL
    assert twenty == {("LSE", "GBP"): 12, ("LSE", "USD"): 1, ("US", "USD"): 7}
    leaving = {ln.symbol: ln.venue for ln in LINES if ln.symbol in LEAVING}
    assert leaving == dict.fromkeys(LEAVING, "US")


def test_every_line_says_whether_an_isa_can_hold_it_and_a_retail_customer_buy_it() -> None:
    flags = {line.symbol: (line.isa, line.retail) for line in LINES}
    refused = {s: held for s, held in flags.items() if held != (True, True)}
    #: a US fund has no UK papers; a bitcoin note a retail customer can buy and an ISA cannot
    assert refused == {**dict.fromkeys(LEAVING, (False, False)), "IB1T": (False, True)}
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
    assert leveraged == {"3LGO": 3, "2MU": 2, "5QQQ": 5}


def test_a_line_on_a_venue_without_a_calendar_cannot_be_made() -> None:
    with pytest.raises(ValueError, match="NYSE"):
        Line("CCC", "NYSE", "USD", 1)


def test_a_suspension_can_be_recorded_only_on_a_day_its_venue_traded() -> None:
    assert Line("AAA", "US", "USD", 1, suspended=frozenset({date(2025, 11, 6)}))
    with pytest.raises(ValueError, match="2025-11-27"):
        Line("AAA", "US", "USD", 1, suspended=frozenset({date(2025, 11, 27)}))


def test_uk_tax_is_a_fact_on_the_line_and_each_of_the_london_lines_pays_none() -> None:
    london = "3LGO 2MU SMGB IITU VHYG 5QQQ IB1T ISF VUSA SGLN VUAG EQQQ IDTL".split()
    taxes = {line.symbol: line.uk_tax for line in LINES if line.venue == "LSE"}
    assert taxes == dict.fromkeys(london, NO_TAX) and NO_TAX == 0
    assert {line.uk_tax for line in LINES} == {NO_TAX}, "a US line pays no UK tax"
    assert Line("BARC", "LSE", "GBP", 1, STAMP_DUTY).uk_tax == Decimal("0.005")
    assert Line("IHG", "LSE", "USD", 1, STAMP_DUTY).uk_tax == STAMP_DUTY  #: quoted in dollars


def test_every_london_line_has_its_confirmed_stamp_duty() -> None:
    london = [ln for ln in (*POLLED_LINES, *AWAITED) if ln.venue == "LSE"]
    kinds = {ln.symbol: "fund" if ln.symbol in FUNDS else "note" for ln in london}
    assert not FUNDS & NOTES and {*FUNDS, *NOTES} == set(kinds), "each London line has one kind"
    assert {ln.uk_tax for ln in london} == {NO_TAX}, "a fund or a note pays nil"
    assert len(london) == 48 and sum(k == "fund" for k in kinds.values()) == 25


def test_every_london_share_and_irish_line_has_its_duty_by_name() -> None:
    #: a fund or a note named nil; a share by its ISIN's country: the UK's 0.5%, Ireland's 1%
    assert all(named_duty(ln) == ln.uk_tax for ln in (*POLLED_LINES, *AWAITED))
    assert SHARE_DUTY == {"GB": STAMP_DUTY, "IE": IRISH_DUTY} and Decimal("0.01") == IRISH_DUTY
    shares = {"GB0031348658": STAMP_DUTY, "IE0003864109": IRISH_DUTY, "IE0005042456": IRISH_DUTY}
    for isin, duty in shares.items():  #: an Irish fund not named a fund is charged as a share
        assert named_duty(Line("GNC", "LSE", "GBP", 1, NO_TAX, isin=isin)) == duty
    assert Line("GNC", "LSE", "GBP", 1, IRISH_DUTY).uk_tax == IRISH_DUTY
    for odd in ("JE00B4T3BW64", None):  #: registered in Jersey; no ISIN at all
        with pytest.raises(ValueError, match=f"GLEN: a London share of ISIN {odd} has no named"):
            named_duty(Line("GLEN", "LSE", "GBP", 1, STAMP_DUTY, isin=odd))


def test_a_line_pays_nil_or_stamp_duty_and_only_a_london_line_can_pay_it() -> None:
    for tax in (Decimal("0.02"), Decimal("-0.005"), Decimal("0.5"), 0.005, 0):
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


def test_spy_and_qqq_are_price_references_never_traded_lines() -> None:
    assert {line.symbol for line in REFERENCE} == LEAVING
    assert not any(x.retail for x in (*REFERENCE, *ADJUSTED))
    assert all(x.retail for x in LINES if x not in REFERENCE)
    assert [a.symbol for a in ADJUSTED] == [f"{r.symbol}-ADJUSTED" for r in REFERENCE]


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
    assert by_market["S&P 500"] == {"VUSA", "VUAG", "SPY"}
    assert by_market["NASDAQ 100"] == {"EQQQ", "QQQ", "5QQQ"}
    assert by_market["GOLD"] == {"3LGO", "SGLN"} and by_market["MU"] == {"MU", "2MU"}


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
    #: one ISIN, one line in each currency (VanEck's fund is SMGB in pounds, SMH in dollars)
    assert len({(ln.isin, ln.currency) for ln in every}) == len(set(every))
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


def test_each_ticker_named_on_14_december_is_a_line_with_its_facts_or_is_named_with_why_not() -> (
    None
):
    #: the paper broker's answers of 14 Dec, planted: symbol -> (venue, currency, ISIN)
    answers = {
        "3LSI": ("LSE", "GBP", "XS3306516876"), "5SPY": ("LSE", "GBP", "XS2399364582"),
        "MAG5": ("LSE", "GBP", "XS2779861249"), "3CON": ("LSE", "GBP", "XS2399367254"),
        "3TSL": ("LSE", "GBP", "XS2757381400"), "SPLT": ("LSE", "GBP", "IE00B4LHWP62"),
        "IISU": ("LSE", "GBP", "IE00B4LN9N13"), "SMH": ("LSE", "USD", "IE00BMC38736"),
        "LPLA": ("LSE", "USD", "JE00B2NFV134"), "ANT": ("US", "USD", "US03703U1079"),
        **{ln.symbol: (ln.venue, ln.currency, ln.isin) for ln in STUDIED},
    }  # fmt: skip
    held = {ln.symbol: (ln.venue, ln.currency, ln.isin) for ln in POLLED_LINES}
    assert {s: held[s] for s in answers} == answers and len(STUDIED) == 11
    assert set(answers) <= {ln.symbol for ln in WATCHED}, "every span is kept for each"
    assert all(ln.underlying and ln.source for ln in NAMED_14_DEC)
    assert {ln.symbol for ln in NAMED_14_DEC}.isdisjoint(ln.symbol for ln in LINES), "no buys"
    assert set(UNKNOWN_TO_BROKER) == {"IHSU", "ICSI"} and not set(UNKNOWN_TO_BROKER) & set(held)
    assert {ln.symbol: ln.leverage for ln in NAMED_14_DEC if ln.leverage > 1} == {
        "3LSI": 3, "5SPY": 5, "MAG5": 5, "3CON": 3, "3TSL": 3, "LPLA": 2,
    }  # fmt: skip


_ISHARES = "https://www.ishares.com/uk/individual/en/products/"
#: Where each fact of a BOARD line was read, 22 Dec 2026: the issuer's own page or factsheet.
ISSUERS = {
    "XMWX": "https://etf.dws.com/download/asset/5f54ef99-b467-4ee2-8c6a-fdf6668f4a06",
    "EIMI": f"{_ISHARES}264659",
    "CBU7": f"{_ISHARES}253744",
    "CBU0": f"{_ISHARES}253745",
    "CMOD": "https://www.invesco.com/content/dam/invesco/uk/en/product-documents/etf/share-class/"
    "factsheet/IE00BD6FTQ80_factsheet_en-uk.pdf",
    "IWDP": f"{_ISHARES}251801",
    "ERNS": f"{_ISHARES}258120",
}


def test_the_boards_london_lines_are_watched_with_their_issuers_facts() -> None:
    """RB-396: the London line of each kind the board judges and the desk could not buy."""
    facts = {ln.symbol: (ln.currency, ln.isa, ln.isin) for ln in BOARD}
    assert facts == {
        "XMWX": ("GBP", None, "IE0006WW1TQ4"), "EIMI": ("USD", True, "IE00BKM4GZ66"),
        "CBU7": ("USD", True, "IE00B3VWN393"), "CMOD": ("USD", True, "IE00BD6FTQ80"),
        "IWDP": ("GBP", True, "IE00B1FZS350"), "ERNS": ("GBP", True, "IE00BCRY6441"),
        "CBU0": ("USD", True, "IE00B3VWN518"),
    }  # fmt: skip
    assert all((ln.venue, ln.leverage, ln.uk_tax) == ("LSE", 1, NO_TAX) for ln in BOARD)
    assert all(ln.source.endswith("read 22 Dec 2026") for ln in BOARD) and set(ISSUERS) == set(
        facts
    )
    assert set(BOARD) <= set(WATCHED) and set(BOARD) <= set(POLLED_LINES), "its listing is asked"
    #: the broker's listing, kept 22 Dec: IWDP in pence, ERNS in pounds, the other two in dollars
    units = {"EIMI": 1, "CMOD": 1, "IWDP": 100, "ERNS": 1}
    assert {ln.symbol: BROKER_LISTINGS[ln.symbol][1] for ln in TRADED if ln in BOARD} == units
    assert set(BOARD).isdisjoint(LINES), "the desk's own rules never buy one"
    priced = {*collector.US, *collector.LONDON}  #: all the canary can price, so all it can red on
    assert priced.isdisjoint(facts), "a line whose unit is not known halts no buying"


def test_a_line_with_no_kept_listing_or_no_isa_answer_is_refused_as_tradable_by_name() -> None:
    """RB-450: refused as it is made tradable, never by a halt the next morning."""
    assert untradable(TRADED) == [], "each traded line's listing is recorded"
    said = untradable((*TRADED, *BOARD))
    assert [why.partition(":")[0] for why in said] == ["XMWX", "CBU7", "CBU0"]
    assert all("no kept broker listing" in why for why in said)
    xmwx = next(ln for ln in BOARD if ln.symbol == "XMWX")
    listed = {"XMWX": ("1", 100), "EIMI": ("2", 1), "CBU7": ("3", 100)}
    assert untradable([xmwx], listed) == ["XMWX: whether an ISA can hold it is not confirmed"]
    eimi, cbu7 = (next(ln for ln in BOARD if ln.symbol == s) for s in ("EIMI", "CBU7"))
    assert untradable([eimi], listed) == []
    assert untradable([cbu7], listed) == ["CBU7: its kept listing prices USD in 100ths"]


def test_a_new_traded_line_with_no_listing_stops_the_master_as_it_loads() -> None:
    source = Path(lines.__file__).read_text(encoding="utf-8")
    named = 'BOARD_TRADED = "'
    assert source.count(named) == 1
    planted = source.replace(named, f"{named}XMWX ")
    with pytest.raises(ValueError, match="not tradable: XMWX: no kept broker listing"):
        exec(compile(planted, lines.__file__, "exec"), {"__name__": "desk.lines"})  # noqa: S102


def test_one_ticker_listed_twice_with_different_facts_is_refused_by_name() -> None:
    import pytest

    from lab import universe

    untaxed = lines.Line("ZZZ", "LSE", "GBP", 1, lines.NO_TAX)
    taxed = lines.Line("ZZZ", "LSE", "GBP", 1, lines.STAMP_DUTY)
    elsewhere = lines.Line("ZZZ", "US", "USD", 1, lines.NO_TAX)

    assert lines.one_each((untaxed,), (untaxed, elsewhere)) == (untaxed, elsewhere)
    with pytest.raises(ValueError, match="ZZZ"):
        lines.one_each((untaxed,), (taxed,))
    held = lines.one_each(lines.POLLED_LINES, universe.UNIVERSE)
    assert len(held) == len({(line.symbol, line.venue) for line in held})


def test_no_data_module_of_the_desk_but_the_master_builds_a_line() -> None:
    """UNI-02: the instrument master is the one writer of a line; any other desk module of the
    data lane that calls Line(...) is a second writer, named here."""
    root = Path(__file__).resolve().parents[2]
    owned = tomllib.loads((root / "manifest" / "data.toml").read_text(encoding="utf-8"))["modules"]
    builders = []
    for name in sorted(owned):
        if not name.startswith("desk/") or name == "desk/lines.py":
            continue
        for node in ast.walk(ast.parse((root / name).read_text(encoding="utf-8"))):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id == "Line"
            ):
                builders.append(f"{name}:{node.lineno}")
    assert builders == [], f"lines built outside the master: {builders}"
    assert [held(v, "ZZZZ").currency for v in ("US", "LSE")] == ["USD", "GBP"]


def _reads_a_name(text: str, where: str) -> list[str]:
    """`where:line` of each row that indexes or tests the letters of a symbol (UNI-06)."""
    reads = re.compile(r"\b(symbol|ticker)(\[|\.(startswith|endswith)\()")
    return [
        f"{where}:{i}: a symbol read" for i, r in enumerate(text.splitlines(), 1) if reads.search(r)
    ]


def test_no_code_reads_a_tickers_facts_from_its_name_and_a_planted_reading_is_named() -> None:
    """UNI-06: a ticker's facts come from reference data, never its name."""
    root = Path(__file__).resolve().parents[2]
    found = [
        f
        for p in sorted([*root.glob("desk/*.py"), *root.glob("lab/*.py")])
        for f in _reads_a_name(p.read_text(encoding="utf-8"), p.name)
    ]
    assert found == []
    planted = "def lev(line):\n    return 3 if line.symbol[0] == '3' else 1\n"
    named = _reads_a_name(planted, "planted.py")
    assert named and "planted.py:2" in named[0]


def test_the_lines_strategies_wait_for_hold_their_currency_and_signed_factor() -> None:
    """The archive's currency of each London line, read 27 Dec 2026 (pence is GBP here), and the
    factor its issuer states: 8 London lines and 18 American funds, each once."""
    london = {ln.symbol: ln for ln in AWAITED if ln.venue == "LSE"}
    american = {ln.symbol: ln for ln in AWAITED if ln.venue == "US"}
    assert (len(london), len(american), len(AWAITED)) == (8, 18, 26)
    dollars = "QQQ3 CSPX CNDX COPA 3GOS".split()
    assert {s for s, ln in london.items() if ln.currency == "USD"} == set(dollars)
    assert all(ln.isin and ln.underlying and ln.source for ln in london.values())
    assert {ln.currency for ln in american.values()} == {"USD"}
    assert {ln.symbol: ln.factor for ln in AWAITED if ln.factor < 0} == {
        **dict.fromkeys("3GOS SPXS SOXS TZA FAZ".split(), -3),
        "SDS": -2,
        "1GIS": -1,
    }
    assert {ln.symbol: ln.factor for ln in AWAITED if ln.factor > 1} == {"QQQ3": 3}
    pounds = {s for s, ln in london.items() if ln.currency == "GBP" and ln.leverage > 1}
    assert not pounds, "a geared pound line's dollar day is not yet judged on entry"
    assert (held("LSE", "QQQ3").currency, held("LSE", "3GOS").factor) == ("USD", -3)


def test_no_line_a_strategy_waits_for_is_traded_or_asked_in_market_hours() -> None:
    """Data only: not in the traded list, the zoo's, nor the list the desk's rounds ask."""
    waited = {(ln.venue, ln.symbol) for ln in AWAITED}
    for others in (LINES, TRADED, POLLED_LINES, intraday.zoo_lines()):
        assert waited.isdisjoint((ln.venue, ln.symbol) for ln in others)
    assert waited.isdisjoint(("LSE", s) for s in BROKER_LISTINGS), "no listing, so untradable"
