"""Contract: a monthly rate table becomes the short-rate line from January 1901."""

from decimal import Decimal

import pytest

from lab import bills

TABLE = """Date,Rate,Source
1900-12-01,3.0,proxy
1901-01-01,3.5,commercial paper
1901-02-01,3.25,commercial paper
1934-03-01,0.5,TB3MS
"""
GOOD = TABLE.rsplit("\n", 2)[0] + "\n"


def test_a_monthly_rate_table_is_a_line_from_1901_naming_each_source() -> None:
    months = bills.monthly(GOOD)
    assert [m.day.isoformat() for m in months] == ["1901-01-01", "1901-02-01"]
    assert months[1].rate == Decimal("3.25")
    assert {m.source for m in months} == {"commercial paper"}


@pytest.mark.parametrize(
    "bad",
    [
        TABLE,  # March 1934 follows February 1901: a missing month
        GOOD.replace("1901-02-01", "1901-04-01"),
        GOOD.replace("3.5", "-1"),
        GOOD.replace("commercial paper", " "),
        GOOD.replace("1900-12-01,3.0,proxy\n1901-01-01", "1901-01-02"),
        GOOD.replace("1900-12-01,3.0,proxy\n1901-01-01", "1901-02-01"),
        GOOD.replace("1901-02-01", "1901-01-01"),
        GOOD.replace("3.5", "Infinity"),
        GOOD.replace("3.5", "abc"),
        GOOD.replace("3.5", "1e9"),
        GOOD.replace("1901-01-01,3.5,commercial paper", "1901-01-01,3.5"),
    ],
)
def test_a_gap_a_bad_rate_or_a_late_start_is_refused(bad: str) -> None:
    with pytest.raises(ValueError, match=r"19\d\d-\d\d-\d\d|does not begin"):
        bills.monthly(bad)
