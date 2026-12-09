"""Contract: Shiller's table becomes the 1901 total-return monthly line."""

from decimal import Decimal

import pytest

from lab import shiller

TABLE = """Date,SP500,Dividend,Earnings
1900-12-01,6.00,0.30,0.5
1901-01-01,6.10,0.24,0.5
1901-02-01,6.10,0.24,0.5
1901-03-01,6.20,0.24,0.5
"""


def test_the_line_begins_in_january_1901_and_reinvests_the_dividend() -> None:
    bars = shiller.total_return(TABLE)
    assert [b.start.strftime("%Y-%m") for b in bars] == ["1901-01", "1901-02", "1901-03"]
    assert bars[0].close == Decimal("6.1000") and bars[0].volume == 0
    assert bars[1].close == Decimal("6.1000") * (Decimal("6.10") + Decimal("0.02")) / Decimal(
        "6.10"
    )
    assert {b.source for b in bars} == {"shiller"}


@pytest.mark.parametrize(
    "bad",
    [
        TABLE.replace("1901-02-01", "1901-04-01"),
        TABLE.replace("6.20", "0"),
        TABLE.split("\n", 2)[0] + "\n1902-01-01,6,0.2,0\n",
    ],
)
def test_a_gap_a_bad_price_or_a_late_start_is_refused(bad: str) -> None:
    with pytest.raises(ValueError):
        shiller.total_return(bad)


#: Welch and Goyal's monthly table: each Index the month's last close, D12 the year's dividends.
MONTH_END = """yyyymm,Index,D12,E12
190012,6.00,0.30,0.5
190101,6.40,0.24,0.5
190102,6.20,0.24,0.5
190103,6.30,0.36,0.5
"""


def test_a_month_end_bar_is_the_months_last_close_never_its_average() -> None:
    bars = shiller.month_end(MONTH_END)
    assert [b.start.strftime("%Y-%m-%d") for b in bars] == [
        "1901-01-01",
        "1901-02-01",
        "1901-03-01",
    ]
    assert bars[0].close == Decimal("6.4000") == bars[0].open == bars[0].low
    second = Decimal("6.40") * (Decimal("6.20") + Decimal("0.02")) / Decimal("6.40")
    assert bars[1].close == second.quantize(Decimal("0.0001"))
    third = second * (Decimal("6.30") + Decimal("0.03")) / Decimal("6.20")
    assert bars[2].close == third.quantize(Decimal("0.0001"))
    assert {b.source for b in bars} == {shiller.FROM_WELCH_GOYAL}
    assert shiller.MONTH_END_LINE.symbol != shiller.LINE.symbol


@pytest.mark.parametrize(
    "bad",
    [
        MONTH_END.replace("190102", "190104"),
        MONTH_END.replace("6.20", "0"),
        MONTH_END.replace("190101", "190113"),
        MONTH_END.split("\n", 2)[0] + "\n190201,6,0.2,0\n",
    ],
)
def test_a_month_end_gap_a_bad_price_or_a_late_start_is_refused(bad: str) -> None:
    with pytest.raises(ValueError):
        shiller.month_end(bad)


def test_the_month_end_price_line_is_the_index_alone_never_its_dividends() -> None:
    bars = shiller.month_end_price(MONTH_END)
    assert [b.close for b in bars] == [Decimal("6.4000"), Decimal("6.2000"), Decimal("6.3000")]
    assert [b.start for b in bars] == [b.start for b in shiller.month_end(MONTH_END)]
    assert shiller.MONTH_END_PRICE_LINE.symbol not in {shiller.MONTH_END_LINE.symbol, "SPXTR"}
