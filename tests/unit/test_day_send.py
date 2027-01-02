"""The day's one send: the round's one cap counts the orders that asked the broker."""

from __future__ import annotations

import sys
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock

import pytest
from test_day_send_untold import AGE, GIVEN
from test_running import FLAT_, MON, _desk

from desk import (
    bar_rounds,
    book,
    day,
    day_send,
    day_zoo,
    handpark,
    intraday,
    paper,
    risk,
    trend,
    venues,
)
from desk.broker import Pretend
from desk.halt import Blocker
from desk.lines import LINES, TRADED, YARDSTICK
from desk.orders import REAL_MONEY_LINES, ZOO_DAY, Order, Refused, Settings, gate, order_id_of
from desk.store import Bar
from desk.strategy import Action, Decision

sys.path.insert(0, str(Path(__file__).parents[1] / "scenes"))  #: the scenes' rehearsal data
from rehearsal import CLEAN, SESSIONS  # noqa: E402  the path above comes first
from rehearsal import LINES as rehearsed  # noqa: E402


def test_one_order_answered_twice_in_a_round_spends_one_slot_of_the_cap(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The zoo's yield sale and its rule's own sell carry one id; the second answer is the old
    fill, so a round of 2 slots holding that id twice still sends; two ids, or one id refused at
    the broker twice (each a real ask), carry the next."""
    line, mon = LINES[0], date(2025, 11, 10)
    five = Decimal(5)
    bar = Bar(mon, five, five, five, five, 10**7)
    monkeypatch.setattr(paper, "MAX_ORDERS", 2)
    once, other = book.Sent("z-zoo_in-A", 1, None), book.Sent("z-desk_in-B", 1, None)
    no = book.Sent("z-zoo_in-A", 0, "refused", Blocker.BROKER)
    rounds = (((once, once), None), ((once, other), Blocker.CARRIED), ((no, no), Blocker.CARRIED))
    for n, (round_, blocker) in enumerate(rounds):
        broker = Pretend({line: (bar,)}, {})
        broker.open(mon)
        order = Order(
            f"20251110-desk_in-{line.symbol}", line, 1, *map(Decimal, (5, 1, 4)), aged=AGE
        )
        room = Settings(Decimal(10_000))
        sent = day_send._send(tmp_path / str(n), broker, order, room, None, **GIVEN, round_=round_)
        assert sent.blocker is blocker and len(broker.submitted()) == (blocker is None)


def test_a_link_lost_reading_the_fills_at_the_rounds_start_sends_nothing_and_lists_each_signal_under_the_broker(  # noqa: E501 (the card's check id)
    tmp_path: Path,
) -> None:
    """A 2110 on the round's first read of the fills sends no order, puts the buy on the
    morning's list under BROKER naming 2110, and the call returns, so the day goes on."""
    from test_day import ARCHIVE, DAYS, FIVE, Door

    from desk import day, halt
    from desk.broker import Disconnected

    broker, on = Pretend(ARCHIVE, {}), DAYS[21]
    broker.open(on)
    door, asked = Door(broker), []

    def blip() -> object:
        asked.append(1)
        raise Disconnected("the gateway says 2110")

    door.fills = blip  # type: ignore[assignment]
    before = {line: tuple(b for b in bars if b.day < on) for line, bars in ARCHIVE.items()}
    sent = day.trade(tmp_path, before, door, FIVE, on, {"GBP": Decimal(1)})
    listed = halt.morning(tmp_path, on)[Blocker.BROKER]
    assert sent == () and not broker.submitted() and len(asked) == 1
    assert listed and all("2110" in b.reason for b in listed)


def test_a_link_lost_looking_for_shares_the_desk_did_not_buy_names_it_and_the_rounds_orders_go(
    tmp_path: Path,
) -> None:
    """A 2110 on the broker's stops, read for strangers, sells none this round, lists
    `-strangers` under BROKER naming 2110, and the day's own buy is still sent."""
    from test_day import ARCHIVE, DAYS, FIVE, Door

    from desk import day, halt
    from desk.broker import Disconnected

    broker, on = Pretend(ARCHIVE, {}), DAYS[21]
    broker.open(on)
    door, asked = Door(broker), list[int]()

    def blip() -> object:
        if not asked:
            asked.append(1)
            raise Disconnected("the gateway says 2110")
        return broker.stops()

    door.stops = blip  # type: ignore[assignment]
    before = {line: tuple(b for b in bars if b.day < on) for line, bars in ARCHIVE.items()}
    day.trade(tmp_path, before, door, FIVE, on, {"GBP": Decimal(1)}, strangers=True)
    listed = halt.morning(tmp_path, on)[Blocker.BROKER]
    assert asked and broker.submitted()
    assert any("-strangers" in b.order_id and "2110" in b.reason for b in listed)


def test_the_one_refusal_refuses_a_buy_against_the_trend_or_market_filter(tmp_path: Path) -> None:
    """The trend and market filters sit in the one refusal, after the hand gates: a line under its
    own 200-day average, a venue index under its own, an index left empty, each said as a GATE;
    a line held already is told held first; above both, None."""
    line = LINES[0]
    index = trend.INDEX[line.venue]

    def bars(closes: list[int]) -> tuple[Bar, ...]:
        return tuple(
            Bar(date(2024, 1, 1), Decimal(c), Decimal(c), Decimal(c), Decimal(c), 1) for c in closes
        )

    up, down = bars(list(range(100, 300))), bars(list(range(300, 100, -1)))
    ask = day_send.refusal
    assert ask(tmp_path, "n", line, {}, up, {index: up}) is None
    own = ask(tmp_path, "n", line, {}, down, {index: up})
    assert own and own[1] is Blocker.GATE and "200-day average" in own[0]
    under = ask(tmp_path, "n", line, {}, up, {index: down})
    assert under and under[1] is Blocker.GATE and index in under[0]
    empty = ask(tmp_path, "n", line, {}, up, {index: ()})
    assert empty and "no fresh bars" in empty[0]
    held = ask(tmp_path, "n", line, {line.symbol: 5}, down, {index: down})
    assert held and held[1] is Blocker.HELD


def test_a_line_whose_fourth_buy_filled_today_is_parked_by_the_desk_and_its_sale_still_goes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _parks_past(tmp_path, monkeypatch, 3)


def test_the_parker_reads_the_one_limit_on_a_lines_buys_in_a_day(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _parks_past(tmp_path, monkeypatch, 2)


def _parks_past(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, limit: int) -> None:
    """One home for the limit: the parker follows it under the desk's name; part fills count once,
    another day's buy not at all; the next buy is refused, a sale goes, lifting frees it."""
    from desk.broker import Fill
    from desk.orders import Sale

    line, mon, five = LINES[0], date(2025, 11, 10), Decimal(5)
    made = [Fill("old", "o0", line.symbol, 1, five, mon - timedelta(days=3))]
    monkeypatch.setattr(risk, "BUYS_PER_LINE_PER_DAY", limit)
    monkeypatch.setattr(book, "fills", lambda _root: tuple(made))
    monkeypatch.setattr(book, "send", lambda *a: book.Sent(a[2].order_id, 1, None))
    for n, order_id in enumerate(["o1", *(f"o{i}" for i in range(1, limit + 2))]):
        assert not handpark.parked(tmp_path), f"parked before {order_id}"
        made.append(Fill(f"e{n}", order_id, line.symbol, 1, five, mon))
        order = Order(order_id, line, 1, five, Decimal(1), Decimal(4))
        day_send._send(tmp_path, Mock(), order, Settings(Decimal(10_000)), None, None)
    why = handpark.held(tmp_path, "desk").get(line.symbol, "")
    assert f"{limit + 1} buys filled" in why, f"not parked past a limit of {limit}: {why!r}"
    refused = day_send.refusal(tmp_path, "n", line, {}, (), {})
    assert refused and refused[1] is Blocker.GATE and why in refused[0]
    sale = Sale("s1", line, 1)
    assert day_send._send(tmp_path, Mock(), sale, Settings(Decimal(10_000)), None, None).filled == 1
    handpark.release(tmp_path, "desk", [line.symbol])
    assert not handpark.parked(tmp_path)


@pytest.mark.parametrize("case", ["isa", "retail", "hand", "held", "trend", "index"])
def test_every_refusal_of_a_buy_is_said_alike_by_the_daily_the_zoo_and_the_five_minute_round(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    """Each refusal planted once: the daily round, the zoo and the five-minute round give the
    same words and blocker for it, so a check one round gains and another lacks turns red; the
    trend and index filters alone are the zoo's and the round's, never the daily five's."""
    friday = MON.date() - timedelta(3)  #: the session before: its last close is not old
    falling = [
        replace(FLAT_[0], day=friday - timedelta(199 - n), close=Decimal(300 - n))
        for n in range(200)
    ]
    desk = _desk(tmp_path, VUAG=falling)[0] if case == "trend" else _desk(tmp_path)[0]
    line, today = YARDSTICK, MON.date()
    if case in ("isa", "retail"):
        line = replace(line, isa=False) if case == "isa" else replace(line, retail=False)
    if case == "hand":
        (tmp_path / handpark.FILE).write_text("symbol,who,why\nVUAG,him,a test\n", encoding="utf-8")
    if case == "held":
        monkeypatch.setattr(book, "positions", lambda _root: {"VUAG": 3})
        monkeypatch.setattr(book, "side", lambda _root, held, _name: held)
    if case == "index":
        index = trend.INDEX[line.venue]
        saved = {ln: s for ln, s in desk.held(today)[0].items() if ln.symbol != index}
        desk = replace(desk, held=Mock(return_value=(saved, set())))
    bars = desk.held(today)[0]
    by_symbol = {ln.symbol: s for ln, s in bars.items()}
    by_symbol = {trend.INDEX[line.venue]: (), **by_symbol} if case == "index" else by_symbol
    d = Decision("flip", "VUAG", today, Action.BUY)
    price, name = (Decimal(40), Decimal(1)), order_id_of(d)
    daily = day._buy(tmp_path, Pretend({}, {}), d, line, price, desk.room, today, None,
                     lambda _: ({}, {}), bars=by_symbol["VUAG"])  # fmt: skip
    zd = Decision("zoo_flip", "VUAG", today, Action.BUY)
    zoo = day_zoo._zoo_buy(tmp_path, Pretend({}, {}), zd, line, price, by_symbol["VUAG"], today,
                           None, [], {"GBP": Decimal(1)}, by_symbol, lambda _: ({}, {}),
                           replace(ZOO_DAY, market_capital=desk.room.capital))  # fmt: skip
    at = venues.hours("LSE", today).open
    buy = intraday.IntradayDecision("flip", "VUAG", at, Action.BUY)
    five = bar_rounds._order(
        desk, desk.room, buy, line, name, Decimal(40), book.positions(tmp_path)
    )
    filtered = case in ("trend", "index")  #: the five name no such filter (his 18 Dec): not theirs
    said = (zoo,) if filtered else (daily, zoo)
    words = {(s.reason or "").split(": ", 1)[-1] for s in said} | {str(five).split(": ", 1)[-1]}
    assert len(words) == 1 and "not sent" in words.pop(), (daily, zoo, five)
    assert zoo.blocker is not None and (daily.blocker is zoo.blocker) is not filtered, daily


def test_a_line_sold_this_morning_is_refused_in_one_set_of_words_on_the_sides_each_round_counts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A sale by a side the round counts refuses the buy in one set of words, HELD: the daily round
    counts the desk's own side, the zoo and the incubation every side; another day, a buy or a
    side not counted leaves it open."""
    mon, tue = date(2025, 11, 10), date(2025, 11, 11)
    fills = [
        Mock(symbol=sym, day=when, quantity=qty, order_id=f"{when:%Y%m%d}-{kind}_r-{sym}")
        for sym, when, qty, kind in (
            ("D", mon, -1, "desk"), ("Z", mon, -1, "zoo"), ("I", mon, -1, "inc"),
            ("B", mon, 1, "desk"), ("O", tue, -1, "desk"),
        )
    ]  # fmt: skip
    monkeypatch.setattr(book, "fills", lambda _root: fills)
    every = ("zoo", "inc", "desk")
    for symbol in "DZIBO":
        for sides in (("desk",), every):
            got = day_send.sold_refusal(tmp_path, "n", symbol, mon, sides)
            counted = symbol in {"D", "Z", "I"} and (sides == every or symbol == "D")
            want = ("n: not sent, " + symbol + " was sold this morning", Blocker.HELD)
            assert got == (want if counted else None), (symbol, sides)


def test_a_buy_on_a_price_a_hundred_times_the_days_before_is_refused_by_name_as_a_unit_fault(
    tmp_path: Path,
) -> None:
    """A line whose newest close is in pence among closes in pounds, or the other way, is not
    bought; a line that only rose a tenth is judged as before."""
    line = LINES[0]

    def bars(*closes: str) -> list[Bar]:
        return [
            Bar(date(2025, 11, 10 + n), *(Decimal(c),) * 4, 10**7) for n, c in enumerate(closes)
        ]

    for wrong in (bars("5", "5", "500"), bars("500", "500", "5")):
        answer = day_send.refusal(tmp_path, "buy-1", line, {}, wrong, {})
        assert answer is not None, "a price a hundred times out was not refused"
        assert line.symbol in answer[0] and "unit" in answer[0]
        assert answer[1] is Blocker.GATE
    assert day_send.refusal(tmp_path, "buy-2", line, {}, bars("5", "5", "5.5"), {}) is None


def test_a_buy_still_resting_unfilled_counts_toward_the_five_lines(tmp_path: Path) -> None:
    """Every line's first buy rests until its next market: held and resting never pass five."""
    rates = {"GBP": Decimal(1), "USD": Decimal("0.79")}
    whole = {**CLEAN, YARDSTICK: CLEAN[rehearsed[1]]}
    market = {x: [b for b in v if b.day <= SESSIONS[50]] for x, v in whole.items()}
    broker = Pretend(market, {}, lagging={x.symbol for x in market})
    room = Settings(Decimal(10_000), lines=REAL_MONEY_LINES)
    for on in SESSIONS[1:51]:
        broker.open(on)
        saved = {x: [b for b in v if b.day <= on] for x, v in market.items() if v[0].day < on}
        day.run(tmp_path, saved, broker, room, on, rates)
        taken = {s for s, _ in broker.holdings()} | {i.rsplit("-", 1)[1] for i in broker.working()}
        assert len(taken) <= 5, f"{on}: {sorted(taken)} held or resting"


def test_a_five_times_buy_passes_only_on_a_clear_trend_of_its_200_closes_at_the_one_refusal(
    tmp_path: Path,
) -> None:
    """His 22 Dec ruling, the trend clear, asked of every five-times buy at the one refusal
    every buyer asks: 200 rising closes pass; too few, a fall, a 50-day under the 200-day or a
    close that is not a number refuse by name; a three-times line is never asked."""
    five = next(line for line in LINES if line.leverage == 5)
    three = replace(five, leverage=3)

    def bars(closes: list[Decimal]) -> list[Bar]:
        start = date(2025, 1, 1)
        return [Bar(start + timedelta(n), c, c, c, c, 10**7) for n, c in enumerate(closes)]

    rising = [Decimal(100) + Decimal("0.1") * n for n in range(200)]
    not_a_number = [*rising]
    not_a_number[100] = Decimal("NaN")
    refused = {
        "too few": rising[1:],
        "a fall": [*rising[:-1], Decimal(90)],
        "a 50-day under the 200-day": [Decimal(100)] * 150 + [Decimal(50)] * 49 + [Decimal(150)],
        "a close not a number": not_a_number,
    }
    assert day_send.rule_refusal(tmp_path, "buy-1", five, {}, bars(rising)) is None
    for why, closes in refused.items():
        answer = day_send.rule_refusal(tmp_path, "buy-1", five, {}, bars(closes))
        assert answer is not None, f"a five-times buy on {why} was let through"
        assert five.symbol in answer[0], f"the refusal on {why} does not name the line"
        assert answer[1] is Blocker.GATE
        assert day_send.rule_refusal(tmp_path, "buy-2", three, {}, bars(closes)) is None, why


def test_while_the_holding_is_switched_on_no_rule_buys_a_twin_of_its_lines(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With BALANCED there a rule's buy moving with VUAG is refused; without it, it is bought."""
    import random

    from desk import balanced, strategy

    days = venues.sessions("LSE", date(2024, 1, 2), date(2025, 3, 31))[-262:]

    def walk(seed: int) -> list[Bar]:
        rng, at, made = random.Random(seed), 50.0, []  # noqa: S311 - made-up prices
        for on in days:
            at *= 1 + rng.uniform(-0.01, 0.01)
            made.append(Bar(on, *(Decimal(f"{at:.4f}"),) * 4, 10**7))
        return made

    named = {x.symbol: x for x in TRADED}
    seeds = {"VUAG": 1, "SGLN": 2, "CMOD": 3, "IDTL": 4, "VUSA": 1, "ISF": 5}
    market = {named[s]: walk(seed) for s, seed in seeds.items()}
    today, eve = days[-1], days[-2]
    picks = tuple(Decision("flip", s, eve, Action.BUY) for s in ("VUSA", "ISF"))
    monkeypatch.setattr(strategy, "today", lambda *_a, **_k: picks)

    def bought(root: Path) -> dict[str, book.Sent]:
        root.mkdir(exist_ok=True)
        broker = Pretend(market, {})
        broker.open(today)
        before = {line: bars[:-1] for line, bars in market.items()}
        rates = {"GBP": Decimal(1), "USD": Decimal("0.8")}
        room = Settings(Decimal(100_000), open_risk=Decimal("0.5"))
        sent = day.trade(root, before, broker, room, today, rates)
        return {x.order_id.split("-")[2]: x for x in sent}

    off = bought(tmp_path / "off")
    assert off["VUSA"].filled and off["ISF"].filled, "with no file nothing changes"
    (tmp_path / "on").mkdir()
    (tmp_path / "on" / balanced.BALANCED_SWITCH).write_text("", encoding="utf-8")
    on = bought(tmp_path / "on")
    assert on["ISF"].filled, "an unrelated line is still bought"
    assert not on["VUSA"].filled, "a twin of VUAG is refused while the holding is on"
    assert "VUSA" in (on["VUSA"].reason or ""), "refused by name"


def test_a_twin_check_says_could_not_tell_and_lets_an_opposite_line_through() -> None:
    """The holding's lines, held or not: a return series not read is said, a line moving against
    them passes, a twin is refused by name, one of the four is not judged against the others."""
    up = (0.01, -0.02, 0.03, -0.01, 0.02)
    four = ("VUAG", "SGLN", "CMOD", "IDTL")
    room = Settings(Decimal(10_000), apart=four)

    def said(symbol: str, moves: dict[str, tuple[float, ...]]) -> str:
        line = next(x for x in TRADED if x.symbol == symbol)
        buy = Order(f"20250328-flip-{symbol}", line, 1, Decimal(10), Decimal(1), Decimal(9))
        try:
            gate(buy, room, {}, moves=moves)
        except Refused as refused:
            return str(refused)
        return ""

    held: dict[str, tuple[float, ...]] = dict.fromkeys(four, up)
    assert "could not" in said("VUSA", {}), "a missing return series was let through"
    assert "could not" in said("VUSA", {"VUSA": up}), "the holding's missing series let through"
    assert said("VUSA", {**held, "VUSA": tuple(-x for x in up)}) == ""
    assert "correlated" in said("VUSA", {**held, "VUSA": up}), "a twin of VUAG passed"
    assert said("VUAG", held) == "", "one of the four was refused against another"
