"""The eponymous rules' publications: each of the twenty-one on file, the twenty the ladder judges
and Mansfield's (read on ratio bars, which no cell serves), is held to its known answers by
`proven`, and code that does not give them, or a rule not on file, is refused."""

from __future__ import annotations

from collections.abc import MutableMapping
from dataclasses import replace
from decimal import Decimal
from typing import cast

import pytest

from desk import eponymous_keltner_channel_trend
from lab import ladder_epon, published, published_epon, reproduce
from lab.published import Published
from lab.published_epon import EPONYMOUS_PUBLISHED, SECONDARY, TESTED, Printed, Replication, Search

RULE = "keltner_channel_trend"


@pytest.fixture(autouse=True)
def _fresh() -> None:
    published.proven.cache_clear()


def test_each_rule_on_file_is_proven_on_its_cases_and_names_its_source() -> None:
    names = ladder_epon.eponymous()
    assert len(names) == 20 and set(EPONYMOUS_PUBLISHED) == {*names, "mansfield_rs_momentum"}
    for name in EPONYMOUS_PUBLISHED:
        assert published.proven(name) is EPONYMOUS_PUBLISHED[name]
        assert name not in published.PUBLISHED and EPONYMOUS_PUBLISHED[name].source.strip()
    assert set(TESTED) == {
        *EPONYMOUS_PUBLISHED,
        "trend_50_200",
        "rsi2_pullback",
        "supertrend_10_3",
        "bollinger_pullback",
    }  #: each one's published test, or where looked
    assert [n for n, t in TESTED.items() if t.candidate] == [
        "donchian_channel_breakout",
        "connors_rsi2",
        "rsi2_pullback",
        "connors_double_7",
        "faber_tactical",
        "trend_50_200",  #: a rule of the desk's five, its author's test found
        "supertrend_10_3",
        "bollinger_pullback",  #: another of the desk's five
    ]
    assert TESTED["darvas_box"].said().startswith("no numbers found free (looked: web search")
    with pytest.raises(ValueError, match="no page read and nowhere looked"):
        Printed(Search.NONE, " ")
    with pytest.raises(ValueError, match="no address, market, period or numbers"):
        Printed(Search.SECOND, "https://x", "SPY")  #: no period, no numbers


def test_double_sevens_row_buys_a_seven_day_closing_low_and_sells_a_seven_day_high() -> None:
    """Connors' Double 7's is a catalogue row of two close-only blocks, proven on its known
    answer: 100..299 then 290 (bought on 200), 295, then 300 (sold on 202), 301."""
    rule = published.proven("connors_double_7")
    assert rule.cases[0].trades == ((200, 202),) and TESTED["connors_double_7"].candidate


def test_double_sevens_published_test_is_its_authors_chapter_and_every_figure_has_a_record_of_its_hand() -> (  # noqa: E501 - the box's named check
    None
):
    """Every rule whose figure is on file for reproduction has a published-test record of the same
    hand; Double 7's is Connors and Alvarez's own, naming the chapter and page, its first year and
    the four numbers the chapter prints, never 'not searched'."""
    for figure in reproduce.FIGURES:
        record = TESTED[figure.strategy]
        assert record.found is Search[figure.hand.name], (figure.strategy, record.found)
        assert record.candidate
    said = TESTED["connors_double_7"].said()
    assert said.startswith("the author's own test: SPY"), said
    for word in ("chapter 10", "page 70", "1993", "153", "0.85", "80.4", "122.36"):
        assert word in said, (word, said)
    with pytest.raises(ValueError, match="no address, market, period or numbers"):
        Printed(Search.AUTHOR, "Connors and Alvarez, a book", "SPY", "1993", "153 trades")


def test_a_rule_off_file_or_with_other_trades_or_other_code_is_refused_by_name(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    book = cast(MutableMapping[str, Published], EPONYMOUS_PUBLISHED)
    rule = book[RULE]
    wrong = replace(rule.cases[0], trades=((9, 11),))
    monkeypatch.setitem(book, RULE, replace(rule, cases=(wrong,)))
    with pytest.raises(
        ValueError, match=r"keltner_channel_trend: the desk's engine is not.*\((9, 11)\)"
    ):
        published.proven(RULE)
    monkeypatch.setitem(book, RULE, rule)
    monkeypatch.setattr(eponymous_keltner_channel_trend, "DAYS", 20)
    with pytest.raises(
        ValueError, match=r"keltner_channel_trend: the desk's engine is not.*\(\) where"
    ):
        published.proven(RULE)
    monkeypatch.undo()
    monkeypatch.delitem(book, RULE)
    with pytest.raises(ValueError, match="keltner_channel_trend: no published rule on file"):
        published.proven(RULE)


def test_a_secondary_figure_names_its_source_and_reproduction_lands_inside_the_range(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    markets = {"connors_rsi2": "SPY", "rsi2_pullback": "S&P 500 index"}  #: each its own market
    markets["supertrend_10_3"] = "S&P 500 index"
    markets["bollinger_pullback"] = markets["donchian_channel_breakout"] = "gold"
    seconds = {n for n, t in TESTED.items() if t.found is Search.SECOND}
    assert seconds == set(SECONDARY) == set(markets)  #: RSI-2 twice, each with its figures
    for name in seconds:
        assert TESTED[name].page in {one.page for one in SECONDARY[name]}
        said = TESTED[name].said()
        assert said.startswith(f"a secondary replication of the rule as coded: {markets[name]}")
    measures = {m.name for m in reproduce.Measure}
    assert all(set(one.figures) <= measures for ones in SECONDARY.values() for one in ones)
    assert published_epon.span("connors_rsi2", "CAGR") == (Decimal("5.0"), Decimal("5.0"))
    rsi2 = SECONDARY["connors_rsi2"][0]
    other = replace(rsi2, figures={"CAGR": Decimal("3.7"), "TRADES": Decimal(149)})
    monkeypatch.setitem(cast(MutableMapping[str, object], SECONDARY), "connors_rsi2", (rsi2, other))
    assert published_epon.span("connors_rsi2", "CAGR") == (Decimal("3.7"), Decimal("5.0"))
    with pytest.raises(ValueError, match="connors_rsi2: no secondary replication prints WINNERS"):
        published_epon.span("connors_rsi2", "WINNERS")
    with pytest.raises(ValueError, match="no address, date, rules or period"):
        replace(rsi2, period=" ")
    with pytest.raises(ValueError, match="prints no number"):
        Replication(rsi2.page, "x", "x", "x", "x", {"CAGR": Decimal("NaN")})
