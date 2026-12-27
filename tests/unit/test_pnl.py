"""pnl: the hourly profit and loss, by a hand-worked day."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars, book, halt, keeper, orders, orders_parts, pnl
from desk.bars import Five
from desk.book import Switch
from desk.broker import Fill
from desk.day import HEADER, RECORDS, Record, _row
from desk.lines import LINES, Line
from desk.orders import Charges, pennies
from desk.pnl import Mood
from desk.store import Bar

MON, FRI = date(2026, 11, 16), date(2026, 11, 13)
NOW = datetime(2026, 11, 16, 14, tzinfo=UTC)
VUAG, EQQQ, UNHELD, IDTL = (
    next(line for line in LINES if line.symbol == s) for s in ("VUAG", "EQQQ", "3LGO", "IDTL")
)
#: Held since Friday: 10 VUAG, 4 EQQQ. Bought today: 2 VUAG at 100.50. Friday's closes 100 and
#: 300; the newest bars 101 and 297. Day, by hand: 10 x 1 + 4 x (-3) + 2 x 0.50 = -1.00, less
#: the buy's costs (`_cost`: the London fee at the desk's schedule, and its spread and slippage
#: rates on the buy's value) at the desk's rates: -1.00 - cost, told to the penny. The market:
#: 1,000 x +1% = 10.00.
BOUGHT = Fill("e1", "o1", "VUAG", 2, Decimal("100.5"), MON)


def _cost(value: Decimal) -> Decimal:
    """A plain line's buy at the desk's own fees and rates (never copied)."""
    plain = Line("P", "LSE", "GBP", 1)
    fee = orders.charges(plain, orders.Leg.BUY, 1, value, Decimal(1)).commission
    return fee + sum(orders_parts.assumed(plain)) * value


def _day(amount: Decimal) -> str:
    return f"{'🟢 Day +' if amount > 0 else '🔴 Day -'}£{abs(pennies(amount)):,.2f}"


TEXT = f"""📊 Desk 14:00 UK
{_day(-1 - _cost(Decimal(201)))} since Fri close, after costs
🔴 EQQQ 4 sh -1.00% since Fri close
🟢 VUAG 12 sh +1.00% since Fri close
🟢 Holding the market: +£10.00 (+1.00% since Fri close)
✅ trading"""


def _report(last: dict[str, str], mood: Mood = Mood.TRADING) -> str:
    closes = {"VUAG": Decimal(100), "EQQQ": Decimal(300)}
    now = {symbol: Decimal(price) for symbol, price in last.items()}
    held = {"VUAG": 10, "EQQQ": 4}
    return pnl.report(NOW, FRI, LINES, held, [BOUGHT], closes, now, {}, Decimal(1000), mood)


def test_the_report_is_the_hand_worked_day_in_a_few_lines() -> None:
    assert _report({"VUAG": "101", "EQQQ": "297"}) == TEXT
    for mood in (Mood.HALTED, Mood.KILLED):
        assert _report({"VUAG": "101", "EQQQ": "297"}, mood).endswith(f"\n{mood.value}")


def test_the_hourly_figures_hold_at_doubled_cost_rates(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(orders_parts, "PLAIN_RATE", orders_parts.PLAIN_RATE * 2)
    day = _day(-1 - _cost(Decimal(201)))
    assert day != TEXT.splitlines()[1].split(" since")[0]
    assert (
        _report({"VUAG": "101", "EQQQ": "297"}).splitlines()[1]
        == f"{day} since Fri close, after costs"
    )


def test_a_line_with_no_bar_yet_is_told_so_and_never_calm() -> None:
    # VUAG held at its close: 4 x (-3) + 2 x (100 - 100.50) = -13.00, less the buy's costs.
    assert _report({"EQQQ": "297"}).splitlines()[1:] == [
        f"{_day(-13 - _cost(Decimal(201)))} since Fri close, after costs",
        "⚠️ No fresh price for VUAG, the market: the day's figure holds them at the Fri close",
        "🔴 EQQQ 4 sh -1.00% since Fri close",
        "⚪ VUAG 12 sh no bar yet",
        "⚪ Holding the market: no bar yet",
        "✅ trading",
    ]


def test_each_figure_names_its_base_and_a_dollar_line_is_converted_once() -> None:
    # EQQQ, flat at Friday's close of 300, bought today at 310 and now 312: the line is measured
    # from its buy, 312 / 310 - 1 = +0.65%; the day, 1 x (312 - 310) = 2.00 less the buy's costs
    # (`_cost` of 310) = 2.00 - cost. IDTL, dollars,
    # held at a close of 9 and now 11 at 0.8 pounds a dollar:
    # 10 x 2 x 0.8 = 16.00; the desk's day 18.00 - cost.
    # VUAG, the yardstick, is unmoved.
    buy = Fill("e3", "o3", "EQQQ", 1, Decimal(310), MON)
    closes = {"VUAG": Decimal(100), "EQQQ": Decimal(300), "IDTL": Decimal(9)}
    last = {"VUAG": Decimal(100), "EQQQ": Decimal(312), "IDTL": Decimal(11)}
    held, rates = {"IDTL": 10}, {"USD": Decimal("0.8")}
    text = pnl.report(
        NOW, FRI, LINES, held, [buy], closes, last, rates, Decimal(1000), Mood.TRADING
    )
    assert text.splitlines()[1:4] == [
        f"{_day(18 - _cost(Decimal(310)))} since Fri close, after costs",
        "🟢 EQQQ 1 sh +0.65% since bought",
        "🟢 IDTL 10 sh +22.22% since Fri close",
    ]


def _at(clock: str) -> datetime:
    return datetime.fromisoformat(f"2026-11-16T{clock}").replace(tzinfo=UTC)


def _desk(tmp_path: Path, kept: int = 2200) -> dict[Line, list[Bar]]:
    """The ledger, the rates and Friday's record (which kept the book worth `kept`) at tmp_path."""
    rows = [("e0", "o0", "VUAG", 10, "99", FRI), ("e2", "o2", "EQQQ", 4, "300", FRI)]
    book._write(tmp_path / book.LEDGER, [book.COLUMNS, *rows, (*BOUGHT.__dict__.values(),)])
    for day in (FRI, MON):
        book.record_rates(tmp_path, day, {"GBP": Decimal(1)})
    nothing = Charges(*(Decimal(0),) * 5)
    record = Record(FRI, Decimal(0), nothing, Decimal(0), (), Decimal(kept), 2, (), 0)
    book._write(tmp_path / RECORDS, [HEADER, _row(record)])
    flat = (Decimal(100),) * 4 + (1,)
    return {VUAG: [Bar(FRI, *flat)], EQQQ: [Bar(FRI, *(Decimal(300),) * 4, 1)], UNHELD: []}


def test_the_hourly_day_figure_is_the_day_records_own(tmp_path: Path) -> None:
    # Held now 12 x 100 + 4 x 300 = 2,400 at the closes; the record kept the book worth 2,300
    # (a loss it carried, or days it withheld): 2,400 - 2,300 - 201 bought - the buy's costs,
    # never the since-the-close sum.
    daily = _desk(tmp_path, kept=2300)
    with bars.writing(tmp_path / keeper.HOT) as round_:  # no bar yet today: the closes stand
        round_.five(EQQQ, [])
    text = pnl.told(tmp_path, tmp_path / keeper.HOT, daily, {}, Decimal(1000), NOW)
    assert (
        text.splitlines()[1] == f"{_day(-101 - _cost(Decimal(201)))} since Fri close, after costs"
    )


def test_the_day_names_the_close_it_is_measured_from_and_a_short_bought_back_is_not_listed(
    tmp_path: Path,
) -> None:
    # The last record with a profit is Thursday's, a session before Friday's close: the Day line
    # names Thursday. 3LGO was sold short on Friday and bought back today: held at nothing, no row.
    daily = _desk(tmp_path)
    flat = (Decimal(10),) * 4 + (1,)
    daily[UNHELD] = [Bar(FRI, *flat)]
    book._write(
        tmp_path / book.LEDGER,
        [
            book.COLUMNS,
            ("e0", "o0", "VUAG", 10, "99", FRI),
            ("e2", "o2", "EQQQ", 4, "300", FRI),
            ("e4", "o4", "3LGO", -1, "10", FRI),
            ("e5", "o5", "3LGO", 1, "10", MON),
            (*BOUGHT.__dict__.values(),),
        ],
    )
    nothing = Charges(*(Decimal(0),) * 5)
    thursday = date(2026, 11, 12)
    record = Record(thursday, Decimal(0), nothing, Decimal(0), (), Decimal(2200), 0, (), 0)
    book._write(tmp_path / RECORDS, [HEADER, _row(record)])
    with bars.writing(tmp_path / keeper.HOT) as round_:
        round_.five(EQQQ, [])
    lines = pnl.told(tmp_path, tmp_path / keeper.HOT, daily, {}, Decimal(1000), NOW).splitlines()
    assert lines[1].endswith("since Thu close, after costs")
    assert [row.split()[1] for row in lines[3:-2]] == ["EQQQ", "VUAG"]


def test_the_message_is_read_from_the_ledger_the_bars_and_the_halts(tmp_path: Path) -> None:
    daily = _desk(tmp_path)

    def flat(c: int) -> tuple[Decimal, Decimal, Decimal, Decimal, int]:
        return (Decimal(c),) * 4 + (1,)

    with bars.writing(tmp_path / keeper.HOT) as round_:  # VUAG: 13:50, 13:55 and 14:00 (unended)
        round_.five(
            VUAG,
            [Five(_at(t), *flat(c)) for t, c in (("13:50", 99), ("13:55", 101), ("14:00", 150))],
        )
        round_.five(EQQQ, [Five(_at("13:55"), *flat(297))])

    def told() -> str:
        return pnl.told(tmp_path, tmp_path / keeper.HOT, daily, {}, Decimal(1000), NOW)

    assert told() == TEXT
    halt.call(tmp_path, NOW, "a crash", by=halt.OPERATOR)
    assert told().endswith(Mood.HALTED.value)
    book.turn(tmp_path, Switch.ON, NOW + timedelta(minutes=1), "drill")
    assert told().endswith(Mood.KILLED.value)
