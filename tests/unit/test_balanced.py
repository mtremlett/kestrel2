"""balanced: the plain four-asset holding's equal-risk shares (RB-1007), and its buys through
the one send (RB-1008)."""

from __future__ import annotations

import inspect
import random
from collections.abc import Callable, Mapping
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from desk import book, day_parts, halt, venues
from desk.book_parts import add
from desk.broker import Fault, Pretend
from desk.halt import Blocker
from desk.lines import TRADED, Line
from desk.orders import REAL_MONEY_LINES, ZOO_ROOM, Charges, Order, Sale, Settings, stop_under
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


def quiet(root: Path, day: date) -> None:
    """A quiet record, nothing made or lost, for each session before day still owed its own."""
    none, one = Decimal(0), timedelta(days=1)
    since = day_parts.recorded_to(root, day_parts.records(root), day) + one
    owed = {on for v in {x.venue for x in TRADED} for on in venues.sessions(v, since, day - one)}
    for on in sorted(owed):
        counted = sum(f.day <= on for f in book.fills(root))
        flat = day_parts.Record(on, none, Charges(*[none] * 5), none, (), none, counted)
        row = day_parts._row(replace(flat, own=none, zoo=none, inc=none))
        assert add(root / day_parts.RECORDS, day_parts.HEADER, [row])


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
        quiet(root, OPEN)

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
    for symbol, swing in zip(FOUR, (0.15, 0.2, 0.2, 0.25), strict=True):
        monkeypatch.setitem(SWINGS, symbol, swing)  #: the card's swings: no line past the cap
    lost = _World(tmp_path / "a", "IITU", EVE, {"IDTL": Fault.DISCONNECT})
    from desk.balanced import _aims as aims_before

    aim = aims_before(lost.root, lost.saved, RATES, (OPEN, EVE), ROOM, {})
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

    #: his 29 Dec: the four cost the pot's free cash, less the other line held and 2 in 100 cash
    bought = book.positions(lost.root)
    paid = {f.symbol: f.price * RATES[LINE[f.symbol].currency] for f in book.fills(lost.root)}
    cost = sum(bought[s] * paid[s] for s in FOUR)
    free = ROOM.capital * (1 - Decimal("0.02")) - bought["IITU"] * paid["IITU"] - ZOO_ROOM.capital
    assert cost <= free, (cost, free)
    assert isinstance(aim, dict), aim
    #: each line within one share of the shares it is aimed at (fees take a share at most)
    assert all(abs(bought[s] - aim[s][0]) <= 1 for s in FOUR), (bought, aim)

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
        return _aims(tmp_path, saved, RATES, (date(2027, 1, 6), on), ROOM, {})

    flat = aims("1")
    assert isinstance(flat, dict) and set(flat) == set(FOUR) and min(flat.values())[0] > 0
    assert aims("1.12") == flat  #: the 12% rise moves neither the swing, the price nor the stop


def test_the_holding_takes_the_pots_free_cash_and_ten_one_share_trials_still_buy(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The four cost the pot less other lines and 2 in 100 cash, and other buys still go."""
    from test_day_send_untold import AGE, GIVEN

    from desk import balanced, day_zoo, orders
    from desk.command import CAPITAL
    from desk.day_send import _send

    for module in (orders, balanced, day_zoo):  #: no zoo allowance, as the card's case has it
        for name in ("ZOO_ROOM", "ZOO_DAY"):
            if hasattr(module, name):
                none = Settings(Decimal("0.01"), new_lines=20, lines=20)
                monkeypatch.setattr(module, name, none)
    for symbol, swing in zip(FOUR, (0.15, 0.2, 0.2, 0.25), strict=True):
        monkeypatch.setitem(SWINGS, symbol, swing)  #: no line past the one-market cap
    prices, room = _planted(), Settings(CAPITAL)
    spare = [
        x for x in TRADED if x.currency in RATES and x.leverage == 1 and x.symbol not in SWINGS
    ][:11]
    #: one share a line at 10 pounds, whatever its currency: the pound price of a dollar line
    prices |= {
        x: [_bar(EVE, Decimal(10) / RATES[x.currency]), _bar(OPEN, Decimal(10) / RATES[x.currency])]
        for x in spare
    }
    broker = Pretend(prices, {})
    book.record_rates(tmp_path, EVE, RATES)
    book.record_rates(tmp_path, OPEN, RATES)

    def made(strategy: str, line: Line, shares: int) -> Order:
        at = prices[line][-2].close
        name, stop = f"{EVE:%Y%m%d}-{strategy}-{line.symbol}", stop_under(line, at)
        return Order(name, line, shares, at, RATES[line.currency], stop, session=EVE, aged=AGE)

    def buy(strategy: str, line: Line, shares: int) -> int:
        return book.send(tmp_path, broker, made(strategy, line, shares), room).filled

    broker.open(EVE)
    assert buy("rsi2_pullback", LINE["ISF"], 100) == 100
    broker.open(OPEN)
    saved = {ln: [b for b in bars if b.day < OPEN] for ln, bars in prices.items()}
    quiet(tmp_path, OPEN)
    balanced.trade(tmp_path, broker, (OPEN, None), saved, RATES, [], room)
    paid = {f.symbol: f.price * RATES[LINE[f.symbol].currency] for f in book.fills(tmp_path)}
    held = book.positions(tmp_path)
    cost = sum(held.get(s, 0) * paid.get(s, Decimal(0)) for s in FOUR)
    aim = CAPITAL * (1 - Decimal("0.02")) - held["ISF"] * paid["ISF"]
    assert aim - sum(paid.get(s, 0) for s in FOUR) <= cost <= aim, (cost, aim)
    assert set(FOUR) <= set(broker.resting_stops()), "each of the four keeps its stop"
    assert [buy("inc_trial", x, 1) for x in spare[:10]] == [1] * 10, "ten trials still buy"
    #: 20,000 pounds, inside the line's fifth and the open-risk room: only the pot can refuse it
    big = _send(tmp_path, broker, made("rsi2_pullback", spare[10], 2000), room, None, **GIVEN)
    assert (big.filled, big.blocker) == (0, Blocker.GATE), big
    assert "never borrows" in str(big.reason), big
    assert buy("rsi2_pullback", spare[10], 1) == 1, "the holding's risk is not counted"


def test_a_fourth_line_bought_after_three_is_sized_to_the_cash_the_three_left(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Three held, another line bought, then the fourth: the four together never pass the pot."""
    for symbol, swing in zip(FOUR, (0.15, 0.2, 0.2, 0.25), strict=True):
        monkeypatch.setitem(SWINGS, symbol, swing)  #: the card's swings: no line past the cap
    from desk import balanced

    lost = _World(tmp_path / "e", "", EVE, {"IDTL": Fault.DISCONNECT})
    room = Settings(ROOM.capital, new_lines=20, lines=20)  #: the new-lines limit is not the subject

    def round_() -> list[book.Sent]:
        sent: list[book.Sent] = []
        balanced.trade(lost.root, lost.broker, (OPEN, None), lost.saved, RATES, sent, room)
        return sent

    first = round_()
    assert sum(1 for s in first if s.filled) == 3, first  #: IDTL drops at its buy, the rest go
    price = lost.saved[LINE["ISF"]][-1].close
    isf = Order(
        f"{OPEN:%Y%m%d}-rsi2_pullback-ISF",
        LINE["ISF"],
        100,
        price,
        Decimal(1),
        stop_under(LINE["ISF"], price),
        session=OPEN,
    )
    assert book.send(lost.root, lost.broker, isf, room).filled == 100
    (again,) = round_()
    assert (again.order_id, again.filled > 0) == (IDS["IDTL"], True), again
    paid = {f.symbol: f.price * RATES[LINE[f.symbol].currency] for f in book.fills(lost.root)}
    total = sum(n * paid[s] for s, n in book.positions(lost.root).items() if n > 0)
    cap = ROOM.capital * (1 - Decimal("0.02")) - ZOO_ROOM.capital
    assert total <= cap, (total, cap)  #: the pot, less cash kept and the zoo's allowance


def test_two_lines_missing_after_a_third_party_buy_never_pass_the_pot(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two lines bought, two dropped, another line bought, then the two: the four pass no pot."""
    for symbol, swing in zip(FOUR, (0.15, 0.2, 0.2, 0.25), strict=True):
        monkeypatch.setitem(SWINGS, symbol, swing)  #: the card's swings: no line past the cap
    from desk import balanced

    faults = {"CMOD": Fault.DISCONNECT, "IDTL": Fault.DISCONNECT}
    lost = _World(tmp_path / "f", "", EVE, faults)
    room = Settings(ROOM.capital, new_lines=20, lines=20)  #: the new-lines limit is not the subject

    def round_() -> list[book.Sent]:
        sent: list[book.Sent] = []
        balanced.trade(lost.root, lost.broker, (OPEN, None), lost.saved, RATES, sent, room)
        return sent

    first = round_()
    assert sum(1 for s in first if s.filled) == 2, first  #: CMOD and IDTL drop at their buys
    price = lost.saved[LINE["ISF"]][-1].close
    isf = Order(
        f"{OPEN:%Y%m%d}-rsi2_pullback-ISF",
        LINE["ISF"],
        200,
        price,
        Decimal(1),
        stop_under(LINE["ISF"], price),
        session=OPEN,
    )
    assert book.send(lost.root, lost.broker, isf, room).filled == 200
    again = round_()
    assert sum(1 for s in again if s.filled) == 2, again
    paid = {f.symbol: f.price * RATES[LINE[f.symbol].currency] for f in book.fills(lost.root)}
    total = sum(n * paid[s] for s, n in book.positions(lost.root).items() if n > 0)
    cap = ROOM.capital * (1 - Decimal("0.02")) - ZOO_ROOM.capital
    assert total <= cap, (total, cap)  #: the pot, less cash kept and the zoo's allowance


def test_month_end_reset_trims_a_drifted_line_once_sales_first_and_leaves_a_line_inside_its_band(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Four aims of a quarter each; then the round itself, on the first session of February."""
    from desk import balanced

    aim = dict.fromkeys(("SPY", "TLT", "GLD", "DBC"), 100)
    held = {"SPY": 120, "TLT": 105, "GLD": 0, "DBC": 100}
    price, band = dict.fromkeys(aim, Decimal(10)), Decimal(4000) * Decimal("0.02")
    assert balanced.month_end_reset(aim, held, price, band) == [("SPY", -20), ("GLD", 100)]
    back = {**held, "SPY": 80}  #: a top-up is a buy like any other: the sales still go first
    assert balanced.month_end_reset(aim, {**back, "DBC": 130}, price, band)[0] == ("DBC", -30)

    for symbol, swing in zip(FOUR, (0.15, 0.2, 0.2, 0.25), strict=True):
        monkeypatch.setitem(SWINGS, symbol, swing)
    sixth, later = date(2027, 1, 6), date(2027, 2, 1)
    prices = _planted()
    for ln, bars in prices.items():
        last = bars[-1].close
        days = venues.sessions("LSE", date(2027, 1, 5), later)
        bars += [_bar(d, last) for d in days]
        if ln.symbol == "CMOD":  #: its stop sells it on 5 January
            first = len(bars) - len(days)
            bars[first] = Bar(days[0], last, last, last / 2, last, 10**7)  #: its low only
    broker = Pretend(prices, {})
    room = Settings(ROOM.capital, new_lines=20, lines=20)

    def round_(on: date) -> list[tuple[str, int]]:
        """The day's round: each line's shares gained or lost by it, in the order traded."""
        broker.open(on)
        book.record_rates(tmp_path, on, RATES)
        quiet(tmp_path, on)
        saved = {ln: [b for b in bars if b.day < on] for ln, bars in prices.items()}
        seen = len(book.fills(tmp_path))
        balanced.trade(tmp_path, broker, (on, None), saved, RATES, [], room)
        return [(f.symbol, f.quantity) for f in book.fills(tmp_path)[seen:]]

    assert len(round_(OPEN)) == 4
    broker.open(date(2027, 1, 5))
    book.record_rates(tmp_path, date(2027, 1, 5), RATES)
    book.collect(tmp_path, broker)
    assert "CMOD" not in book.positions(tmp_path), "the stop sold it"
    assert round_(sixth) == [], "the daily buy never buys back a line sold this month"
    start = book.positions(tmp_path)
    extra = start["VUAG"] // 3
    line, at = LINE["VUAG"], prices[LINE["VUAG"]][-1].close
    name = f"{sixth:%Y%m%d}-rsi2_pullback-VUAG"
    order = Order(name, line, extra, at, Decimal(1), stop_under(line, at), session=sixth)
    assert book.send(tmp_path, broker, order, Settings(ROOM.capital * 10)).filled == extra
    cut = Sale(f"{sixth:%Y%m%d}-rsi2_pullback-SGLN", LINE["SGLN"], start["SGLN"] // 4, sixth)
    assert book.send(tmp_path, broker, cut, room).filled == cut.quantity
    went = round_(later)
    assert [s for s, _ in went] == ["VUAG", "SGLN", "CMOD"], went
    assert went[0][1] < 0 < min(went[1][1], went[2][1])
    for s in ("VUAG", "SGLN"):  #: each ends near its aim: a top-up buys the shortfall only
        assert abs(book.positions(tmp_path)[s] - start[s]) <= start[s] // 20, s
    assert dict(broker.stops()) == book.positions(tmp_path)


def test_a_reset_top_up_takes_only_the_cash_the_lines_inside_the_band_left(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Three lines 1 in 100 of the capital over, not sold; one 4 under, bought 1 in 100 only."""
    from desk import balanced

    for symbol, swing in zip(FOUR, (0.15, 0.2, 0.2, 0.25), strict=True):
        monkeypatch.setitem(SWINGS, symbol, swing)  #: no line past the one-market cap
    world = _World(tmp_path / "g", "", OPEN, {})
    world.broker = Pretend(_planted(), {})  #: not yet opened: the buys below are the eve's
    aims = balanced._aims(world.root, world.saved, RATES, (OPEN, EVE), ROOM, {}, every=True)
    assert isinstance(aims, dict)
    price = {s: world.saved[LINE[s]][-1].close * RATES[LINE[s].currency] for s in FOUR}
    world.broker.open(EVE)
    book.record_rates(world.root, EVE, RATES)
    for s, off in zip(FOUR, ("-0.04", "0.01", "0.01", "0.01"), strict=True):
        line, at = LINE[s], world.saved[LINE[s]][-1].close
        n = aims[s][0] + int(ROOM.capital * Decimal(off) / price[s])
        name, fx = f"{EVE:%Y%m%d}-rsi2_pullback-{s}", RATES[line.currency]
        order = Order(name, line, n, at, fx, stop_under(line, at), session=EVE)
        big = Settings(ROOM.capital * 20, new_lines=20, lines=20)
        assert book.send(world.root, world.broker, order, big).filled == n
    world.broker.open(OPEN)
    quiet(world.root, OPEN)
    before = book.positions(world.root)
    world.round(balanced.trade)
    after = book.positions(world.root)
    assert after["VUAG"] > before["VUAG"], "topped up"
    pool = sum(pounds for _, pounds in aims.values())
    assert sum(after[s] * price[s] for s in FOUR) <= pool, "never past the pot"
