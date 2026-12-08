"""day money: the day's worth, heat, currency split and idle interest are priced at the rate the
caller hands them, the one door for the pound, never a rates file each reads for itself."""

from datetime import date
from decimal import Decimal
from pathlib import Path

from desk import book, day_money, venues
from desk.broker import Fill
from desk.lines import Line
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
    assert day_money.idle_interest(tmp_path, archive, DAYS[3], _handed, POUND, YEARLY) == (
        book.interest(tmp_path, archive, POUND, YEARLY, DAYS[0], DAYS[3])
    )
    del handed[DAYS[1]]  #: the handed rate has none for the sale's day, though the file has
    assert day_money.fx_split(tmp_path, archive, DAYS[3], _handed) is None
    assert day_money.idle_interest(tmp_path, archive, DAYS[3], _handed, POUND, YEARLY) is None
    del handed[DAYS[3]]
    assert day_money.worth(tmp_path, archive, DAYS[3], _handed) == (
        Decimal(0),
        ("U" + day_money.NO_RATE_OWED,),
    )
    assert day_money.heat(tmp_path, archive, DAYS[3], _handed) is None
