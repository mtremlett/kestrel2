"""A sale booked twice with the broker flat (8 Dec, MSTR; pattern 20)."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from test_day import DAYS, MARKET, _run, _short_z

from desk import book, day, day_parts, halt
from desk.broker import Fill, Pretend
from desk.halt import Blocker
from desk.orders import Charges, Order, Refused, Settings, gate


def test_a_sale_booked_twice_with_the_broker_flat_is_named_and_its_record_withheld(
    tmp_path: Path,
) -> None:
    """One execution booked twice, the broker flat: reckon sees no difference, only the ledger's own
    short (day.short) names the line and withholds the record's profit; nothing is bought back."""
    broker, record = _short_z(tmp_path, twice=True)
    listed = [b for b in halt.morning(tmp_path, DAYS[21])[Blocker.UNREAD] if b.order_id == "Z"]
    assert len(listed) == 1 and "one booked twice" in listed[0].reason
    assert (record.profit, "Z" in record.mismatches) == (None, True)
    assert not [o for o in broker.submitted() if "-Z" in o], "bought back with the account flat"


def test_a_buy_filled_in_parts_is_counted_whole_never_by_its_last_part(tmp_path: Path) -> None:
    """A buy of 2 filled 1 + 1 and its stop selling 2 is within its buy: no order is named, and a
    line short by another order names only that order."""
    book.record_rates(tmp_path, DAYS[21], {"GBP": Decimal(1)})
    buy, on = f"{DAYS[21]:%Y%m%d}-zoo_x-Z", DAYS[21]
    parts = [Fill(f"p{n}.01", buy, "Z", 1, Decimal(10), on) for n in (1, 2)]
    book._record(tmp_path, [*parts, Fill("z2.01", f"{buy}-stop", "Z", -2, Decimal(9), on)])
    assert day.short(tmp_path) == {}, "a stop within its buy's parts named"
    exits = [f"{buy}-tp1-d20250204", f"{on:%Y%m%d}-goflat-Z", f"{buy}y-stop"]
    book._record(
        tmp_path, [Fill(f"q{n}.01", i, "Z", -1, Decimal(9), on) for n, i in enumerate(exits)]
    )
    reason = day.short(tmp_path)["Z"]
    assert f"{buy}y-stop sold 1 for a buy of 0" in reason, "a stop with no buy not named"
    assert exits[0] not in reason and exits[1] not in reason, "a legitimate exit named"
    assert f"{buy}-stop sold" not in reason


def test_a_stray_line_withholds_the_whole_profit_but_never_the_agreeing_sides(
    tmp_path: Path,
) -> None:
    """A line only the broker holds is named and the whole book's profit withheld; each side whose
    own lines agree still writes the profit of the trips it closed (17 Dec's blank row)."""
    clean, stray, held = (Pretend(MARKET, {}) for _ in range(3))
    for name, broker in (("clean", clean), ("stray", stray), ("held", held)):
        _run(tmp_path / name, broker, DAYS[21])
    stray.inject("Z", 5)  #: nobody's book holds Z
    held.inject("A", 1)  #: the desk's own line, a share more at the broker than in its book
    agreed = _run(tmp_path / "clean", clean, DAYS[22])
    record = _run(tmp_path / "stray", stray, DAYS[22])
    assert (record.profit, record.mismatches, record.counts) == (None, ("Z",), False)
    assert agreed.own is not None
    assert record.own == agreed.own, "the desk's own closed trips were not written"
    assert day.records(tmp_path / "stray")[-1] == record, "not kept as it was published"
    assert _run(tmp_path / "held", held, DAYS[22]).own is None, "a side with a differing line"
    sent, bar = tmp_path / "sent", next(iter(MARKET.values()))[21]
    broker = Pretend(MARKET, {})
    _run(sent, broker, DAYS[21])
    book.intend(sent, f"{DAYS[22]:%Y%m%d}-r-Z", ("r", "Z", DAYS[21]), bar)
    broker.inject("Z", 5)  #: the desk's order for Z filled and the book never heard
    record = _run(sent, broker, DAYS[22])
    assert (record.own, record.zoo) == (None, agreed.zoo), "the side that ordered the stray line"


def test_a_day_after_a_withheld_one_buys_nothing_and_says_the_loss_limit_cannot_be_judged(
    tmp_path: Path,
) -> None:
    """RB-370: a withheld day's loss is unknown, so the next day of its week buys nothing past a
    limit no one can judge, and says so; a new week, which no older loss limits, buys and is
    quiet (21 Dec told him of a Friday that could not limit a Monday)."""
    free = Charges(*[Decimal(0)] * 5)
    monday, tuesday = date(2025, 11, 10), date(2025, 11, 11)
    lost = day.Record(monday, None, free, Decimal(0), ("A",), Decimal(0), 0)
    friday = replace(lost, day=monday - timedelta(3))
    line = next(iter(MARKET))
    order = Order("o-1", line, 1, *map(Decimal, (50, 1, 45)))
    room, told = Settings(Decimal(10_000)), list[tuple[str, str]]()
    book._write(tmp_path / day.RECORDS, [day.HEADER, day._row(friday)])
    day_parts._alert(tmp_path, monday, room, lambda n, w: told.append((n, w)))
    assert not told and day.standing(tmp_path, monday).unjudged is None
    gate(order, room, {}, day.standing(tmp_path, monday))
    book._write(tmp_path / day.RECORDS, [day.HEADER, day._row(friday), day._row(lost)])
    day_parts._alert(tmp_path, tuesday, room, lambda n, w: told.append((n, w)))
    assert [name for name, _ in told] == [f"drawdown {tuesday}"], "an unknown loss passed unsaid"
    assert "cannot be judged" in told[0][1] and str(monday) in told[0][1]
    with pytest.raises(Refused, match=f"no one can judge: {monday} has no profit figure"):
        gate(order, room, {}, day.standing(tmp_path, tuesday))
    kept = replace(lost, own=Decimal(-5), own_worth=Decimal(0))  #: a stray, the desk's own known
    book._write(tmp_path / day.RECORDS, [day.HEADER, day._row(kept)])
    assert day.standing(tmp_path, tuesday).day_loss == 5
    gate(order, room, {}, day.standing(tmp_path, tuesday))
