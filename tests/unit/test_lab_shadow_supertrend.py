from collections.abc import Sequence
from datetime import date, timedelta
from decimal import Decimal

from desk.lines import LINES
from desk.orders import Leg, charges
from desk.store import Bar
from lab import shadow, shadow_supertrend
from lab.shadow_supertrend import held


def _hours(closes: Sequence[int]) -> list[Bar]:
    day = date(2024, 1, 1)
    return [
        Bar(day + timedelta(k), Decimal(c), Decimal(c + 5), Decimal(c - 5), Decimal(c), 1000)
        for k, c in enumerate(closes)
    ]


def test_a_rise_is_held_by_both_a_fall_by_neither_and_a_bounce_in_a_fall_by_the_plain_flip_alone() -> (  # noqa: E501 the named check
    None
):
    rise = [10000 + 10 * k for k in range(400)]
    fall = [40000 - 50 * k for k in range(400)]
    bounce = fall + [fall[-1] + 400 * j for j in range(1, 9)]
    crash = rise + [rise[-1] - 3000]

    up = held(_hours(rise))
    assert (up.filtered[-1], up.plain[-1]) == (True, True)
    down = held(_hours(fall))
    assert (down.filtered[-1], down.plain[-1]) == (False, False)
    jump = held(_hours(bounce))
    assert (jump.filtered[-1], jump.plain[-1]) == (False, True)
    dropped = held(_hours(crash))
    assert (dropped.filtered[-2], dropped.plain[-2]) == (True, True)
    assert (dropped.filtered[-1], dropped.plain[-1]) == (False, False)
    assert len(up.plain) == len(up.filtered) == len(rise)
    early = held(_hours(bounce[:250]))
    assert (early.filtered, early.plain) == (jump.filtered[:250], jump.plain[:250])


def _priced(closes: list[int]) -> list[Bar]:
    day = date(2024, 1, 1)
    return [
        Bar(day + timedelta(k), Decimal(c) / 100, Decimal(c + 5) / 100, Decimal(c - 5) / 100,
            Decimal(c) / 100, 1000)
        for k, c in enumerate(closes)
    ]  # fmt: skip


def test_each_supertrend_holding_keeps_its_own_pretend_account_filled_at_the_next_open_with_every_cost() -> (  # noqa: E501 the named check
    None
):
    line = next(x for x in LINES if x.venue == "LSE" and x.currency == "GBP" and x.leverage > 1)
    rise = _priced([10000 + 10 * k for k in range(400)])
    fall = _priced([40000 - 50 * k for k in range(400)])

    rows = {r.name: r for r in shadow_supertrend.accounts(line, rise)}
    assert sorted(rows) == ["supertrend filtered", "supertrend plain"]
    plain = held(rise).plain
    k = plain.index(True)
    price, last = rise[k + 1].open, rise[-1].close
    shares = shadow._shares(line, price, Decimal(1), shadow.ACCOUNT)
    cash = shadow.ACCOUNT - shadow._paid(line, shares, price, Decimal(1))
    worth = cash + shares * last - charges(line, Leg.SALE, shares, last, Decimal(1)).total
    assert rows["supertrend plain"].gain == worth - shadow.ACCOUNT
    assert rows["supertrend plain"].trades == rows["supertrend filtered"].trades == 1
    assert rows["supertrend plain"].gain > rows["supertrend filtered"].gain > 0
    assert rows["supertrend plain"].first_day == rise[0].day
    assert shadow.SAYS in shadow.render(tuple(rows.values()))

    down = {r.name: r for r in shadow_supertrend.accounts(line, fall)}
    assert [(r.trades, r.gain) for r in down.values()] == [(0, Decimal(0))] * 2
