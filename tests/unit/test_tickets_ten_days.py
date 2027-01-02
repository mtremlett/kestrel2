"""A judged strategy's five-times fund is sold on its tenth trading day, as the desk's own is."""

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from desk import book, day, strategy, tickets, venues
from desk.broker import Pretend
from desk.lines import TRADED, Line
from desk.orders import Settings
from desk.store import Bar

FIVE = next(x for x in TRADED if x.leverage == 5)
PLAIN = next(x for x in TRADED if (x.venue, x.currency, x.leverage) == (FIVE.venue, "GBP", 1))
ROOM, RATES = Settings(Decimal(234_000)), {"GBP": Decimal(1), "USD": Decimal("0.8")}
DAYS = venues.sessions(FIVE.venue, date(2025, 1, 2), date(2025, 11, 25))
BOUGHT = len(DAYS) - 11  #: the round of this session buys; the last of DAYS is ten after it


def _bars() -> list[Bar]:
    """A clear and calm trend: a day up, a day down, always over two days before."""
    close, made = Decimal("0.5"), list[Bar]()
    for n, on in enumerate(DAYS):
        close = (close * Decimal("1.012" if n % 2 else "0.996")).quantize(Decimal("0.0001"))
        made.append(Bar(on, close, close * Decimal("1.01"), close * Decimal("0.99"), close, 10**9))
    return made


def _held(root: Path, broker: Pretend, prices: dict[Line, list[Bar]], n: int) -> dict[str, int]:
    """What is held after the desk's round of the nth session, the ticket wanting its line still."""
    on, closed = DAYS[n], venues.sessions(tickets.JUDGED_AT, date(2025, 10, 1), DAYS[n - 1])[-1]
    broker.open(on)
    (line,) = prices
    answer = {"strategy": "geared trend", "verdict": "passed", "judged": "2025-11-01"}
    one = tickets.Ticket("geared trend", "passed", (line.symbol,), answer, tickets.DOLLARS)
    given = tickets.Handed(closed, (one,), {"geared trend": answer})
    (root / "preflight.record").write_text(f"PREFLIGHT {on:%a %d %b}: READY.\n", encoding="utf-8")
    saved = {x: [b for b in bars if b.day < on] for x, bars in prices.items()}
    day.trade(root, saved, broker, ROOM, on, RATES, handed=given)
    return {symbol: shares for symbol, shares in book.positions(root).items() if shares}


@pytest.mark.parametrize("line", [PLAIN, FIVE], ids=["plain", "five times"])
def test_a_tickets_five_times_fund_is_sold_on_its_tenth_trading_day_and_a_plain_one_is_kept(
    line: Line, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(strategy, "STRATEGIES", {})  #: the desk's own rules decide nothing here
    prices = {line: _bars()}
    broker, one = Pretend(prices, {}), {line.symbol: 1}
    assert _held(tmp_path, broker, prices, BOUGHT) == one, "the ticket's one share was not bought"
    for n in range(BOUGHT + 1, BOUGHT + 10):
        assert _held(tmp_path, broker, prices, n) == one, f"sold early, on day {n - BOUGHT}"
    left = _held(tmp_path, broker, prices, BOUGHT + 10)
    assert left == ({} if line is FIVE else one), f"held after its tenth trading day: {left}"
    sold = tmp_path / tickets.SOLD_ON
    why = sold.read_text(encoding="utf-8") if sold.exists() else ""
    assert ("held ten trading days" in why) is (line is FIVE), why
