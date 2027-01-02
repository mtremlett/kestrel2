"""day money: the day's worth, heat, currency split and idle interest are priced at the rate the
caller hands them, the one door for the pound, never a rates file each reads for itself."""

from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

from desk import book, day_money, venues
from desk.broker import Fill, Pretend
from desk.day import HEADER, RECORDS, Record, _row, publish, records
from desk.lines import LINES, YARDSTICK, Line
from desk.orders import Order, Sale, Settings
from desk.risk import Unrated
from desk.store import Bar

DAYS = venues.sessions("LSE", date(2025, 1, 6), date(2025, 1, 10))[:4]
POUND, YEARLY = Decimal(1000), Decimal("0.04")


def test_the_days_money_prices_at_the_rate_it_is_handed_never_the_rates_file(
    tmp_path: Path,
) -> None:
    handed = dict(zip(DAYS, map(Decimal, ("0.8", "0.9", "0.9", "1")), strict=True))

    def _handed(currency: str, day: date) -> Decimal:
        if currency != "USD" or day not in handed:
            raise ValueError(f"no {currency} rate kept for {day}")
        return handed[day]

    line = Line("U", "LSE", "USD", 1)
    ten = Decimal(10)
    archive = {line: tuple(Bar(d, ten, ten, ten, ten, 10**7) for d in DAYS)}
    buy, sale = (
        Fill("1", "a", "U", 10, Decimal(10), DAYS[0]),
        Fill("2", "c", "U", -4, Decimal(10), DAYS[1]),
    )
    book._record(tmp_path, [buy, sale])
    book._write(tmp_path / book.STOPS, [book.LEVELS, ("a-stop", 9)])
    for day in (DAYS[0], *DAYS[2:], DAYS[1]):  #: the file says 0.5 each day, the sale's day last
        assert day_money.fx_split(tmp_path, archive, DAYS[3], _handed) is None, "book owes one"
        book.record_rates(tmp_path, day, {"USD": Decimal("0.5")})
    #: 6 shares held at 10, each £1.00 a dollar on the day handed: the file's rate gives half
    assert day_money.worth(tmp_path, archive, DAYS[3], _handed) == (Decimal(60), ())
    assert day_money.heat(tmp_path, archive, DAYS[3], _handed) == Decimal("6.00")
    #: the 4 sold gained 0.1 a dollar on 40 dollars; the 6 held 0.2 on 60: the file's, nothing
    assert day_money.fx_split(tmp_path, archive, DAYS[3], _handed) == (
        Decimal(4),
        Decimal(-4),
        Decimal(12),
    )
    kept = [(DAYS[0], YEARLY)]
    assert day_money.kept_interest(tmp_path, archive, DAYS[3], _handed, POUND, kept) == (
        book.interest(tmp_path, archive, POUND, YEARLY, DAYS[0], DAYS[3])
    )
    del handed[DAYS[1]]  #: the handed rate has none for the sale's day, though the file has
    assert day_money.fx_split(tmp_path, archive, DAYS[3], _handed) is None
    assert day_money.kept_interest(tmp_path, archive, DAYS[3], _handed, POUND, kept) is None
    del handed[DAYS[3]]
    assert day_money.worth(tmp_path, archive, DAYS[3], _handed) == (
        Decimal(0),
        ("U" + day_money.NO_RATE_OWED,),
    )
    assert day_money.heat(tmp_path, archive, DAYS[3], _handed) is None


def test_a_held_line_missing_from_lines_is_named_and_the_days_record_kept(
    tmp_path: Path,
) -> None:
    """Pattern 20: X, the zoo's, leaves LINES the day it is bought, before any record counts it;
    U, the desk's, bought then and partly sold the next day as prices move, is recorded each day
    as on a desk that never bought X: its worth, costs and profit; X is named, never guessed."""
    on, one = venues.sessions("LSE", date(2025, 1, 3), date(2025, 1, 8)), Decimal(1)
    made: dict[tuple[str, date], Record] = {}
    u, x = Line("U", "LSE", "GBP", 1), Line("X", "LSE", "GBP", 1)
    bars = tuple(
        Bar(d, p, p, p, p, 10**7)
        for d, p in zip(on, map(Decimal, ("9", "10", "11", "12")), strict=True)
    )
    traded, kept = {u: bars, x: bars, YARDSTICK: bars}, {u: bars, YARDSTICK: bars}
    for desk, bought in (("gone", {u: "a-bb", x: "b-zoo_k"}), ("alone", {u: "a-bb"})):
        root, broker = tmp_path / desk, Pretend(traded, {})
        for d in on:
            book.record_rates(root, d, {"GBP": one})
        for d, orders in (
            (on[1], [Order(i, s, 10, bars[1].open, one, one) for s, i in bought.items()]),
            (on[2], [Sale("c-bb", u, 4)]),
        ):
            broker.open(d)
            for order in orders:
                broker.place(order)
            made[desk, d] = publish(root, kept, broker, Settings(POUND), d)
    for d in on[1:3]:
        gone, alone = made["gone", d], made["alone", d]
        assert gone.mismatches == ("X" + day_money.LEFT_LINES,) and gone.profit is None
        assert alone.own == alone.profit and alone.own, "U's own money is not the test's"
        assert (gone.worth, gone.own, gone.own_worth) == (alone.worth, alone.own, alone.own_worth)
        assert (gone.zoo, gone.zoo_worth, gone.heat, gone.currency, gone.interest) == (None,) * 5
    #: the withheld day's costs carried, as for a close owed: U's both days', never X's
    assert gone.costs.total == made["alone", on[1]].costs.total + alone.costs.total > 0
    assert records(tmp_path / "gone")[-1] == gone and not day_money.is_owed(gone.mismatches[0])
    assert book._rate_owed(tmp_path / "gone", kept) == (), "X's fill read as owed its rate"


def test_the_currency_split_with_a_held_line_owed_its_close_is_withheld_never_priced_older(
    tmp_path: Path,
) -> None:
    """BIC-04: U, held, with no bar yet for the day, has its open currency gain not known (None),
    never priced at the day before's close; its bar come, the split prices it at that close."""
    line, closes = Line("U", "LSE", "USD", 1), map(Decimal, ("10", "10", "10", "12"))
    bars = tuple(Bar(d, c, c, c, c, 10**7) for d, c in zip(DAYS, closes, strict=True))
    book._record(tmp_path, [Fill("1", "a", "U", 10, Decimal(10), DAYS[0])])
    book.record_rates(tmp_path, DAYS[0], {"USD": Decimal("0.8")})

    def _rate(currency: str, day: date) -> Decimal:
        return Decimal("0.8") if (currency, day) == ("USD", DAYS[0]) else Decimal(1)

    assert day_money.fx_split(tmp_path, {line: bars[:3]}, DAYS[3], _rate) is None
    #: 10 shares at the day's 12, the dollar up 0.2 in pounds since the buy: 24, no trip closed
    split = day_money.fx_split(tmp_path, {line: bars}, DAYS[3], _rate)
    assert split == (Decimal(0), Decimal(0), Decimal(24))


def test_the_days_record_keeps_the_incubating_rules_profit_and_worth_apart(
    tmp_path: Path,
) -> None:
    """R-MONEY-87: U, the desk's, and V, an INCUBATE rule's, each 10 bought at 10 and closing 11
    then 12 and 13: V's day is its own (inc), never the desk's (own); a file kept before inc reads
    with inc blank; V's next day, its close owed, withholds inc and the profit, never own, and
    the day after carries V's two days from the last record before inc, its worth priced afresh."""
    on, one = venues.sessions("LSE", date(2025, 1, 3), date(2025, 1, 9)), Decimal(1)
    u, v = Line("U", "LSE", "GBP", 1), Line("V", "LSE", "GBP", 1)
    bars = tuple(
        Bar(d, p, p, p, p, 10**7)
        for d, p in zip(on, map(Decimal, ("9", "10", "11", "12", "13")), strict=True)
    )
    archive, broker = {u: bars, v: bars, YARDSTICK: bars}, Pretend({u: bars, v: bars}, {})
    for d in on:
        book.record_rates(tmp_path, d, {"GBP": one})
    broker.open(on[1])
    for i, line in (("a-bb", u), ("a-inc_bb", v)):
        broker.place(Order(i, line, 10, bars[1].open, one, one))
    made = [publish(tmp_path, archive, broker, Settings(POUND), d) for d in on[1:3]]
    for r in made:
        assert r.own is not None and r.inc is not None and r.zoo == 0, "each side priced"
        assert r.own == r.inc and r.profit == r.own + r.inc, "V is never U's"
    pounds = (Decimal(10), Decimal(110), Decimal(110))  #: U's day, U's and V's worth at 11
    assert (made[1].own, made[1].own_worth, made[1].inc_worth) == pounds
    before = [n for n in HEADER if n not in ("inc", "inc_worth")]  #: the header kept before inc
    rows = [[x for n, x in zip(HEADER, _row(r), strict=False) if n in before] for r in made]
    book._write(tmp_path / RECORDS, [before, *rows])
    blank = [replace(r, inc=None, inc_worth=None) for r in made]
    assert list(records(tmp_path)) == blank, "a file kept before inc reads, inc blank"
    late = {**archive, v: bars[:3]}  #: V owed its close of the 12
    owed = publish(tmp_path, late, broker, Settings(POUND), on[3])  #: U at 12
    assert owed.inc is None is owed.profit and owed.own == 10 and owed.zoo == 0, "inc withheld"
    last = publish(tmp_path, archive, broker, Settings(POUND), on[4])  #: both at 13
    parts = (last.own, last.zoo, last.inc, last.inc_worth, last.profit)  #: profit: own + zoo + inc
    assert parts == tuple(map(Decimal, (10, 0, 20, 130, 40))), "V's two days, never lost"


def test_a_held_line_missing_from_the_rounds_bars_still_counts_toward_its_markets_cap(
    tmp_path: Path,
) -> None:
    """RB-1004: 10 shares of the London S&P 500 line held, bought at 50, exposure asked in the US
    round with Apple's bars alone: the S&P 500 is counted at the fill's price, today's rate and
    its leverage, Apple's own as before, and with no rate for the pound it reads Unrated."""
    vusa, apple = (next(x for x in LINES if x.symbol == s) for s in ("VUSA", "AAPL"))
    ten = Decimal(10)
    bars = {apple: (Bar(DAYS[0], ten, ten, ten, ten, 10**7),)}
    book._record(
        tmp_path,
        [
            Fill("1", "a", "VUSA", 10, Decimal(50), DAYS[0]),
            Fill("2", "b", "AAPL", 3, ten, DAYS[0]),
        ],
    )
    rates = {"GBP": Decimal(1), "USD": Decimal("0.8")}
    total = day_money.exposure(tmp_path, bars, rates)
    assert total == {"S&P 500": Decimal(500) * vusa.leverage, "AAPL": Decimal(24)}
    assert isinstance(day_money.exposure(tmp_path, bars, {"USD": Decimal(1)})["S&P 500"], Unrated)
