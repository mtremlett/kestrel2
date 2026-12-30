"""balanced: the plain four-asset holding's equal-risk shares (RB-1007), and its buys through
the one send (RB-1008)."""

from __future__ import annotations

import inspect
import random
from collections.abc import Callable, Mapping
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from desk import book, halt, venues
from desk.broker import Fault, Pretend
from desk.halt import Blocker
from desk.lines import TRADED, Line
from desk.orders import REAL_MONEY_LINES, Order, Settings, stop_under
from desk.store import Bar

OPEN, EVE = date(2027, 1, 4), date(2026, 12, 31)  #: the first session of the year, the one before
RATES, ROOM = (
    {"GBP": Decimal(1), "USD": Decimal("0.8")},
    Settings(Decimal(234_000), lines=REAL_MONEY_LINES),
)
FOUR = ("VUAG", "SGLN", "CMOD", "IDTL")
SWINGS = {"VUAG": 0.1, "SGLN": 0.2, "CMOD": 0.2, "IDTL": 0.4, "IITU": 0.2, "ISF": 0.2}
LINE = {line.symbol: line for line in TRADED if line.symbol in SWINGS}
IDS = {s: f"{EVE:%Y%m%d}-balanced-{s}" for s in FOUR}


def _days(end: date, n: int) -> list[date]:
    out: list[date] = []
    d = end
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d)
        d -= timedelta(days=1)
    return out[::-1]


def _closes(yearly: float, n: int) -> list[tuple[date, Decimal]]:
    daily = yearly / 252**0.5
    price, out = 100.0, []
    for k, d in enumerate(_days(date(2026, 12, 31), n)):
        out.append((d, Decimal(str(round(price, 6)))))
        price *= 1 + daily * (1 if k % 2 == 0 else -1)
    return out


def test_four_lines_swinging_ten_twenty_twenty_forty_get_pounds_in_proportion_inside_the_open_risk_cap() -> (  # noqa: E501 - the check is named by the card
    None
):
    from desk.balanced import equal_risk_shares

    swings = {"VUAG": 0.10, "SGLN": 0.20, "CMOD": 0.20, "IDTL": 0.40}
    closes = {s: _closes(v, 300) for s, v in swings.items()}
    closes["IDTL"].append((date(2027, 1, 4), closes["IDTL"][-1][1] * 3))  # after the month end
    last = {s: c[-1][1] for s, c in closes.items() if s != "IDTL"}
    last["IDTL"] = closes["IDTL"][-2][1]
    stops = {s: p * Decimal("0.9") for s, p in last.items()}
    capital, cap, held = Decimal(1_000_000), Decimal("0.03"), {"IITU": Decimal(5_000)}
    sized = equal_risk_shares(closes, stops, held, capital, cap, on=date(2027, 1, 4))
    assert sized.short == ()
    pounds = {s: sized.shares[s] * last[s] for s in swings}
    for s, ratio in (("VUAG", 4), ("SGLN", 2), ("CMOD", 2)):
        assert abs(pounds[s] / pounds["IDTL"] - ratio) < Decimal("0.1") * ratio, (s, pounds)
    risk = sum((sized.shares[s] * (last[s] - stops[s]) for s in swings), Decimal(0))
    room = capital * cap - held["IITU"]
    assert Decimal("0.95") * room < risk <= room
    full = equal_risk_shares(closes, stops, {"IITU": capital * cap}, capital, cap, date(2027, 1, 4))
    assert full.short == () and set(full.shares.values()) == {0}
    closes["CMOD"] = closes["CMOD"][-100:]
    short = equal_risk_shares(closes, stops, held, capital, cap, on=date(2027, 1, 4))
    assert short.short == ("CMOD",) and dict(short.shares) == {}


def _bar(on: date, price: Decimal) -> Bar:
    return Bar(on, price, price * Decimal("1.005"), price * Decimal("0.995"), price, 10**7)


def _planted() -> dict[Line, list[Bar]]:
    """Each line's own seeded walk to the year's last close, and an opening day at that close."""
    out = dict[Line, list[Bar]]()
    for n, (symbol, swing) in enumerate(SWINGS.items()):
        draw, price, bars = random.Random(n), 100.0, list[Bar]()  # noqa: S311 - planted prices
        for on in venues.sessions("LSE", date(2025, 10, 1), EVE):
            price *= 1 + draw.gauss(0, swing / 252**0.5)
            bars.append(_bar(on, Decimal(str(round(price, 2)))))
        out[LINE[symbol]] = [*bars, _bar(OPEN, bars[-1].close)]
    return out


class _World:
    """The desk's folder, a pretend broker open on the day, and one line the desk holds."""

    def __init__(
        self, root: Path, owns: str, on: date, faults: Mapping[str, Fault], slow: str = ""
    ) -> None:
        root.mkdir()
        self.root, prices = root, _planted()
        self.saved = {ln: [b for b in bars if b.day < OPEN] for ln, bars in prices.items()}
        self.broker = Pretend(prices, faults, lagging={slow} - {""})
        book.record_rates(root, OPEN, RATES)
        self.broker.open(on)
        for own in owns.split():
            line = LINE[own]
            price = next(b.close for b in prices[line] if b.day == on)
            name = f"{EVE:%Y%m%d}-rsi2_pullback-{own}"
            order = Order(name, line, 100, price, Decimal(1), stop_under(line, price), session=EVE)
            assert book.send(root, self.broker, order, ROOM).filled == 100
        if on < OPEN:
            self.broker.open(OPEN)

    def round(self, trade: Callable[..., None]) -> list[book.Sent]:
        sent = list[book.Sent]()
        trade(self.root, self.broker, (OPEN, None), self.saved, RATES, sent, ROOM)
        return sent

    def listed(self) -> list[tuple[str, Blocker, str]]:
        """The morning's one list, as he reads it."""
        rows = halt.morning(self.root, OPEN).items()
        return [(b.order_id, kind, b.reason) for kind, blocked in rows for b in blocked]


def test_four_buys_go_once_across_two_rounds_and_a_fifth_new_line_is_refused_by_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    lost = _World(tmp_path / "a", "IITU", EVE, {"IDTL": Fault.DISCONNECT})
    fifth = _World(tmp_path / "b", "ISF", OPEN, {})
    short = _World(tmp_path / "c", "IITU", EVE, {})
    real, asked = book.send, list[dict[str, Any]]()

    def send(*args: Any, **named: Any) -> book.Sent:
        asked.append(inspect.signature(real).bind(*args, **named).arguments)
        return real(*args, **named)

    monkeypatch.setattr(book, "send", send)

    from desk import balanced

    #: the link drops at one line's buy
    first = {s.order_id: s for s in lost.round(balanced.trade)}
    assert set(first) == set(IDS.values())
    assert first[IDS["IDTL"]].blocker is Blocker.BROKER
    assert IDS["IDTL"] in [name for name, _, _ in lost.listed()]
    (again,) = lost.round(balanced.trade)  #: only the line not held is asked for again
    assert (again.order_id, again.blocker) == (IDS["IDTL"], None) and again.filled > 0
    assert lost.round(balanced.trade) == []
    assert IDS["IDTL"] not in [name for name, _, _ in lost.listed()]
    ids = lost.broker.submitted()
    assert sorted(ids[1:]) == sorted(IDS.values())  #: after the desk's own buy, each once
    assert dict(lost.broker.stops()) == book.positions(lost.root)
    chained = {link.order_id: link.filled for link in book.chains(lost.root)}  #: signal to fill
    assert chained == {IDS[s]: n for s, n in book.positions(lost.root).items() if s in IDS}
    assert asked
    for one in asked:  #: no check of the one gate is handed None, and each is about this line
        assert None not in [one.get(k) for k in ("standing", "exposure", "moves", "traded")]
        assert one["order"].line.symbol in one["moves"] and one["traded"] > 0

    from desk.balanced import equal_risk_shares

    pounds = {s: RATES[LINE[s].currency] for s in FOUR}
    closes = {s: [(b.day, b.close * pounds[s]) for b in lost.saved[LINE[s]]] for s in FOUR}
    stops = {s: stop_under(LINE[s], closes[s][-1][1]) for s in FOUR}
    price = lost.saved[LINE["IITU"]][-1].close
    held = {"IITU": 100 * (price - stop_under(LINE["IITU"], price))}
    target = equal_risk_shares(closes, stops, held, ROOM.capital, ROOM.open_risk, on=OPEN)
    bought = book.positions(lost.root)
    assert all(abs(bought[s] - target.shares[s]) <= 1 for s in FOUR), (bought, target.shares)

    #: one new line was the desk's own today, so four more is one too many
    *went, refused = fifth.round(balanced.trade)
    assert len(went) == 3 and all(s.filled and s.blocker is None for s in went)
    assert (refused.filled, refused.blocker) == (0, Blocker.GATE)
    assert "4 new lines" in str(refused.reason)
    assert (refused.order_id, Blocker.GATE, refused.reason) in fifth.listed()

    short.saved[LINE["CMOD"]] = short.saved[LINE["CMOD"]][-100:]
    before = short.broker.submitted()
    short.round(balanced.trade)
    assert short.broker.submitted() == before  #: a line short of bars: nothing at all is bought
    assert any("CMOD" in reason for _, _, reason in short.listed())

    slow = _World(tmp_path / "d", "IITU ISF", EVE, {}, slow="VUAG")
    working, capped = [s for s in slow.round(balanced.trade) if not s.filled]
    assert (working.order_id, capped.order_id) == (IDS["VUAG"], IDS["IDTL"])
    assert "5 holdings already" in str(capped.reason)  #: a buy still working is held
    assert IDS["VUAG"] not in [s.order_id for s in slow.round(balanced.trade)]  #: never twice


def test_lines_up_twelve_per_cent_since_the_month_end_are_sized_at_its_close_and_stop(
    tmp_path: Path,
) -> None:
    from desk.balanced import _aims

    def aims(rise: str) -> object:  #: a bar of 5 January, its close this much over the year's last
        on, planted = date(2027, 1, 5), _planted()
        saved = {ln: [*b, _bar(on, b[-1].close * Decimal(rise))] for ln, b in planted.items()}
        return _aims(tmp_path, saved, RATES, (date(2027, 1, 6), on), ROOM)

    flat = aims("1")
    assert isinstance(flat, dict) and set(flat) == set(FOUR) and min(flat.values()) > 0
    assert aims("1.12") == flat  #: the 12% rise moves neither the swing, the price nor the stop
