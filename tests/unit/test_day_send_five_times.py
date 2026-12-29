"""A judged strategy's paper ticket on a five-times fund meets his wild-market rule."""

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from desk import book, day, day_send, strategy, tickets, venues
from desk.broker import Pretend
from desk.halt import Blocker
from desk.lines import TRADED, Line
from desk.orders import Settings
from desk.store import Bar

FIVE = next(x for x in TRADED if x.leverage == 5)
ROOM, RATES = Settings(Decimal(234_000)), {"GBP": Decimal(1), "USD": Decimal("0.8")}
#: the last of these sessions is the round's own day, the one before it the ticket's close
DAYS = venues.sessions(FIVE.venue, date(2025, 1, 2), date(2025, 11, 11))


def _bars(up: str, down: str) -> list[Bar]:
    """A clear trend: a day up, a day down, always ending higher than two days before."""
    close, made = Decimal("0.5"), list[Bar]()
    for n, on in enumerate(DAYS):
        close = (close * Decimal(up if n % 2 else down)).quantize(Decimal("0.0001"))
        made.append(Bar(on, close, close * Decimal("1.01"), close * Decimal("0.99"), close, 10**9))
    return made


def _round(root: Path, prices: dict[Line, list[Bar]]) -> tuple[book.Sent, ...]:
    """The desk's own round of the last day, one judged strategy's ticket wanting the fund."""
    root.mkdir()
    broker = Pretend(prices, {})
    broker.open(DAYS[-1])
    answer = {"strategy": "geared trend", "verdict": "passed", "judged": "2025-11-01"}
    one = tickets.Ticket("geared trend", "passed", (FIVE.symbol,), answer, tickets.DOLLARS)
    given = tickets.Handed(DAYS[-2], (one,), {"geared trend": answer})
    on = DAYS[-1]
    (root / "preflight.record").write_text(f"PREFLIGHT {on:%a %d %b}: READY.\n", encoding="utf-8")
    saved = {x: [b for b in bars if b.day < on] for x, bars in prices.items()}
    return day.trade(root, saved, broker, ROOM, on, RATES, handed=given)


def test_a_ticket_on_a_five_times_fund_is_refused_while_its_market_swings_fifteen_per_cent_a_year(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(strategy, "STRATEGIES", {})  #: the desk's own rules decide nothing here
    (calm,) = _round(tmp_path / "calm", {FIVE: _bars("1.012", "0.996")})
    assert calm.filled == 1, f"a calm market's fund is bought as today: {calm}"
    (wild,) = _round(tmp_path / "wild", {FIVE: _bars("1.07", "0.95")})
    assert (wild.filled, wild.blocker) == (0, Blocker.GATE), f"bought on a wild market: {wild}"
    assert "swing" in str(wild.reason), wild.reason
    assert not book.fills(tmp_path / "wild"), "a refused ticket reached the broker"
    short = day_send.rule_refusal(tmp_path, "t", FIVE, {}, _bars("1.012", "0.996")[-20:])
    assert short and "19 daily moves" in short[0], f"too few moves to judge: {short}"
