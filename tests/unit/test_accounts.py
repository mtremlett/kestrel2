"""A company's own figures from the regulator's free file, known from the day after filing."""

import json
from datetime import date
from decimal import Decimal

import pytest

from desk import accounts

FIRST = {"start": "2009-01-01", "end": "2009-12-31", "val": 100, "accn": "1-10-1"}
AGAIN = FIRST | {"val": 90, "accn": "1-10-9", "filed": "2010-08-02"}  #: the same year, restated
NEXT = {"start": "2010-01-01", "end": "2010-12-31", "val": 1.25, "accn": "1-11-1"}


def _page(*rows: dict[str, object]) -> bytes:
    """A made-up company's file, in the regulator's own shape."""
    income = {"label": "Net income", "units": {"USD": list(rows)}}
    return json.dumps(
        {"cik": 7, "entityName": "Made Up", "facts": {"us-gaap": {"Net": income}}}
    ).encode()


def test_a_figure_is_known_from_the_day_after_it_was_filed_and_a_restated_one_never_before() -> (
    None
):
    """Dated by the day filed, never by the period's end; no later filing is seen early."""
    figures = accounts.read(
        _page(FIRST | {"filed": "2010-02-10"}, AGAIN, NEXT | {"filed": "2011-02-09"})
    )

    def told(*day: int) -> list[Decimal]:
        return [figure.value for figure in accounts.known(figures, "Net", date(*day))]

    assert told(2009, 12, 31) == told(2010, 2, 10) == []
    assert told(2010, 2, 11) == told(2010, 8, 2) == [Decimal(100)]
    assert told(2010, 8, 3) == told(2011, 2, 9) == [Decimal(90)]
    assert told(2011, 2, 10) == [Decimal(90), Decimal("1.25")]
    kept = accounts.known(figures, "Net", date(2010, 2, 11))[0]
    assert (kept.company, kept.unit) == (7, "USD")
    assert (kept.start, kept.end, kept.filed) == (
        date(2009, 1, 1), date(2009, 12, 31), date(2010, 2, 10),
    )  # fmt: skip
    for bad in ({}, {"filed": "2009-12-30"}, {"filed": "2010-02-10", "val": "much"}):
        with pytest.raises(ValueError, match="Net"):
            accounts.read(_page(FIRST | bad))
