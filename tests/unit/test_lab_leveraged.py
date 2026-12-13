"""Contract: a modelled leveraged fund matches the real one or is refused; no day reads ahead."""

from datetime import date, timedelta
from decimal import Decimal

import pytest

from lab import leveraged
from lab.bills import Month

DAYS = [date(2020, 1, 1) + timedelta(days=i) for i in range(1100)]
INDEX = [(d, Decimal(100) + i % 7 + i // 10) for i, d in enumerate(DAYS)]
BILLS = [Month(date(2019 + k // 12, k % 12 + 1, 1), Decimal(2), "TB3MS") for k in range(48)]
FEE, SPREAD = Decimal("0.0095"), Decimal("0.005")


def flat(index: list[tuple[date, Decimal]]) -> list[leveraged.Day]:
    return [leveraged.Day(d, c, c, c, c) for d, c in index]


def made(index: list[tuple[date, Decimal]] = INDEX, fee: Decimal = FEE) -> leveraged.Modelled:
    return leveraged.model(flat(index), BILLS, 3, fee, SPREAD)


def test_a_modelled_leveraged_fund_matches_the_real_one_or_is_refused() -> None:
    fund = made()
    assert fund.name == "3x modelled" and fund.closes[0] == INDEX[0]
    real = made(fee=Decimal("0.0145")).closes[100:]  # a real fund dearer by half a point
    assert leveraged.checked(fund, real) is fund
    with pytest.raises(ValueError, match="a year, the real fund"):
        leveraged.checked(fund, made(fee=Decimal("0.019")).closes)
    with pytest.raises(ValueError, match="does not follow"):
        leveraged.checked(fund, fund.closes[::-1])
    with pytest.raises(ValueError, match="fewer than two days"):
        leveraged.checked(fund, [(date(2030, 1, 1), Decimal(1)), (date(2030, 1, 2), Decimal(1))])


def test_a_day_reads_no_later_close_and_a_bad_history_is_refused() -> None:
    changed = INDEX[:200] + [(d, c * 2) for d, c in INDEX[200:]]
    assert made(changed).closes[:200] == made().closes[:200]
    for bad in (INDEX[:1], INDEX[1:2] + INDEX[:1], [(DAYS[0], Decimal(0)), INDEX[1]]):
        with pytest.raises(ValueError):
            made(bad)
    with pytest.raises(ValueError, match="no short rate"):
        leveraged.model(flat(INDEX), BILLS[:3], 3, FEE, SPREAD)


def test_a_days_cost_is_worked_by_hand_at_the_rate_of_the_month_before_its_own() -> None:
    rates = [Month(date(2020, m, 1), Decimal(m), "TB3MS") for m in (1, 2, 3)]  # 1, 2, 3 percent
    index = [(date(2020, 3, 2), Decimal(100)), (date(2020, 3, 3), Decimal(101))]
    fund = leveraged.model(flat(index), rates, 3, Decimal("0.01"), Decimal("0.005"))
    yearly = Decimal("0.01") + 2 * (
        Decimal("0.02") + Decimal("0.005")
    )  # February's 2%, not March's
    assert abs(fund.closes[1][1] - 100 * (1 + Decimal("0.03") - yearly / 365)) < Decimal("1e-9")
    over = [(date(2020, 2, 28), Decimal(100)), (date(2020, 3, 2), Decimal(101))]  # Friday to Monday
    cost = Decimal("0.01") + 2 * (Decimal("0.01") + Decimal("0.005"))  # January's 1%, three days
    got = leveraged.model(flat(over), rates, 3, Decimal("0.01"), Decimal("0.005")).closes[1][1]
    assert abs(got - 100 * (1 + Decimal("0.03") - cost * 3 / 365)) < Decimal("1e-9")
    with pytest.raises(ValueError, match="wiped out"):
        leveraged.model(
            flat([index[0], (index[1][0], Decimal(60))]), rates, 3, Decimal(0), Decimal(0)
        )


def test_a_modelled_day_carries_its_open_high_and_low_by_the_multiple() -> None:
    rates = [Month(date(2020, m, 1), Decimal(0), "TB3MS") for m in (1, 2, 3)]
    one, two = date(2020, 3, 2), date(2020, 3, 3)
    day = leveraged.Day(two, Decimal(101), Decimal(104), Decimal(98), Decimal(102))
    start = leveraged.Day(one, *[Decimal(100)] * 4)
    free = (Decimal(0), Decimal(0))
    fund = leveraged.model([start, day], rates, 3, *free)
    got = fund.days[1]
    assert (got.open, got.high, got.low, got.close) == tuple(map(Decimal, (103, 112, 94, 106)))
    assert fund.closes[1] == (two, got.close) and fund.days[0] == start
    cost = leveraged.model([start, day], rates, 3, Decimal("0.0365"), Decimal(0)).days[1]
    assert got.low - cost.low == got.high - cost.high == got.close - cost.close > 0
    wipe = leveraged.Day(two, Decimal(101), Decimal(104), Decimal(60), Decimal(102))
    with pytest.raises(ValueError, match="wiped out"):
        leveraged.model([start, wipe], rates, 3, *free)  # its low alone would wipe it out
