"""A sale booked twice with the broker flat (8 Dec, MSTR; pattern 20)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

from test_day import DAYS, MARKET, _run, _short_z

from desk import book, day, day_parts, halt
from desk.broker import Fill, Pretend
from desk.halt import Blocker
from desk.orders import Charges, Settings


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


def test_an_order_the_desk_refused_itself_never_blanks_the_days_figure(tmp_path: Path) -> None:
    """RB-370: a buy a halt refused never left the desk, so a stray share of its line at the broker
    is not its doing, and the desk's figure is worked out from its own fills and closes. A send
    never answered, or one the broker's door did not take whole, may have made the stray."""
    bar, name = next(iter(MARKET.values()))[21], f"{DAYS[22]:%Y%m%d}-r-Z"
    refused = book.Sent(name, 0, "a halt is in force", Blocker.HALT)
    cut = book.Sent(name, 0, "the link was lost", Blocker.BROKER)
    own = dict[str, Decimal | None]()
    ways: dict[str, tuple[book.Sent | None, ...]] = {
        "never asked": (),
        "refused": (refused, refused),
        "lost, then refused": (None, refused),
        "cut, then refused": (cut, refused),
    }
    for way, answers in ways.items():
        root, broker = tmp_path / way, Pretend(MARKET, {})
        _run(root, broker, DAYS[21])
        for answer in answers:
            made = book.intend(root, name, ("r", "Z", DAYS[21]), bar)
            if answer is not None:
                book.chain(root, made, answer)
        broker.inject("Z", 5)
        record = _run(root, broker, DAYS[22])
        assert (record.profit, record.mismatches) == (None, ("Z",)), f"{way}: the stray unsaid"
        own[way] = record.own
    assert own["never asked"] is not None and own["refused"] == own["never asked"]
    assert own["lost, then refused"] is None and own["cut, then refused"] is None


def test_a_day_after_a_withheld_one_tells_him_the_loss_limit_cannot_be_judged(
    tmp_path: Path,
) -> None:
    """A withheld day's loss is unknown: the next day says so, and never reads it as no loss."""
    free = Charges(*[Decimal(0)] * 5)
    monday, tuesday = date(2025, 11, 10), date(2025, 11, 11)
    lost = day.Record(monday, None, free, Decimal(0), ("A",), Decimal(0), 0)
    book._write(tmp_path / day.RECORDS, [day.HEADER, day._row(lost)])
    told: list[tuple[str, str]] = []
    day_parts._alert(tmp_path, tuesday, Settings(Decimal(10_000)), lambda n, w: told.append((n, w)))
    assert [name for name, _ in told] == [f"drawdown {tuesday}"], "an unknown loss passed unsaid"
    assert "cannot be judged" in told[0][1] and str(monday) in told[0][1]
