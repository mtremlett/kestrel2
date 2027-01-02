"""A row's pick may pass over its best funds and take the next ones."""

from __future__ import annotations

from datetime import date
from typing import Any

import numpy as np
import pytest

from desk import venues
from lab.card_rows import Row

FUNDS = ["XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY"]
_YEAR = (date(2019, 1, 1), date(2019, 12, 31))


def _raw(**pick: Any) -> dict[str, Any]:
    """Nine funds ranked by one month: the case's returns fall from 9 to 1 per cent as listed."""
    closes = {fund: [100, 109 - n] for n, fund in enumerate(FUNDS)}
    after = int(pick.get("after", 0))
    wants = " ".join(FUNDS[after : after + pick["top"]])
    return {
        "card": "momentum-rank/planted.md",
        "card_sha256": "0" * 64,
        "lines": FUNDS,
        "when": "month_end",
        "score": {"months": 1},
        "pick": {"ties": "listed", **pick},
        "fill": "next_open",
        "cases": [{"first": "2019-01", "closes": closes, "wants": [wants]}],
    }


def _held(**pick: Any) -> set[str]:
    """What the row holds after a month in which the last listed rose most."""
    row = Row.parse("planted", _raw(**pick))
    ends = tuple(d for d in venues.sessions("US", *_YEAR) if d.day >= 28)
    ends = tuple(a for a, b in zip(ends, ends[1:], strict=False) if a.month != b.month)[:2]
    closes = np.array([[100.0] * 9, [101.0 + n for n in range(9)]])
    return {fund for fund, share in zip(FUNDS, row.decide(closes, ends)[-1], strict=True) if share}


def test_a_pick_passes_over_as_many_of_the_best_as_it_says_and_none_when_it_does_not() -> None:
    """Passing over three takes the fourth to sixth; none said is the best three, as today; too
    many passed over for its number, or a count that is no whole number from 0, is refused."""
    assert _held(top=3) == {"XLU", "XLV", "XLY"}
    assert _held(top=3, after=0) == {"XLU", "XLV", "XLY"}
    assert _held(top=3, after=3) == {"XLI", "XLK", "XLP"}
    assert _held(top=2, after=1) == {"XLU", "XLV"}
    assert _held(top=3, after=6) == {"XLB", "XLE", "XLF"}
    for wrong in (7, -1, 1.5):
        with pytest.raises(ValueError, match="after"):
            _held(top=3, after=wrong)
