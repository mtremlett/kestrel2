"""The planted night without the dollar's rate gives that rate back once the day is over."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest

from desk import book
from desk.incidents import one_line_prices

ON = date(2020, 6, 8)
RATES = {"GBP": Decimal(1), "USD": Decimal("0.782289")}


def test_a_day_without_the_dollars_rate_has_it_kept_once_the_day_is_lived(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """22 Dec: world 48 sold AAPL by its resting order on such a day, the day's rate never came,
    and SimCity's book withheld its profit on each of the 1,684 days after."""
    life = SimpleNamespace(rates=RATES, desk=tmp_path, begun=lambda _: ())
    during: list[object] = []

    def lived(life: SimpleNamespace, on: date, *_: object) -> None:
        during.append(dict(life.rates))
        book.record_rates(life.desk, on, life.rates)

    monkeypatch.setattr(one_line_prices, "_lived", lived)
    one_line_prices._no_rate(cast("Any", life), ON)
    assert during == [{"GBP": Decimal(1)}], "the night did not take the dollar's rate away"
    assert life.rates == RATES
    assert book.rate(tmp_path, "USD", ON) == RATES["USD"]
