"""restop: the stop is set from the fill (R-RUNNER-220): a buy sized on the signal close leaves
its stop there, and the next step moves it to 10% under the fill's own price, once."""

from __future__ import annotations

from dataclasses import astuple
from datetime import date
from decimal import ROUND_FLOOR, Decimal
from pathlib import Path
from unittest.mock import Mock

import pytest

from desk import book, book_parts, day, halt, restop, simcity_fills, venues
from desk.bars_form import PLACES
from desk.broker import Disconnected, Fill, Pretend
from desk.halt import Blocker
from desk.lines import Line
from desk.orders import Order, Settings
from desk.store import Bar

DAYS = venues.sessions("LSE", date(2025, 1, 6), date(2025, 2, 28))[:23]
LINE = Line("A", "LSE", "GBP", 1)
ROOM, POUNDS = Settings(Decimal(10_000)), {"GBP": Decimal(1)}


def _bars(open_: str) -> tuple[Bar, ...]:
    """Twenty flat days, a close of 9 that Bollinger buys, then a morning opening at open_."""
    flat = [Bar(on, *(Decimal(10),) * 4, 10**7) for on in DAYS[:20]]
    signal = Bar(DAYS[20], *(Decimal(9),) * 4, 10**7)
    opened = Decimal(open_)
    return (
        *flat,
        signal,
        Bar(DAYS[21], opened, opened + 1, opened - Decimal("0.2"), opened, 10**7),
    )


@pytest.mark.parametrize(
    ("open_", "first", "due"), [("8.5", "8.1", "7.65"), ("9.5", "8.1", "8.55"), ("9", "8.1", None)]
)
def test_a_fills_stop_rests_ten_percent_under_the_fill_and_is_moved_once(
    tmp_path: Path, open_: str, first: str, due: str | None
) -> None:
    bars = _bars(open_)
    broker = Pretend({LINE: bars}, {})
    broker.open(DAYS[21])
    before = {LINE: bars[:21]}
    day.trade(tmp_path, before, broker, ROOM, DAYS[21], POUNDS)
    restop.move(tmp_path, broker, before)
    level = Decimal(due or first)
    assert broker.resting_stops()["A"][1] == level and book.positions(tmp_path)["A"] > 0
    kept = [v for name, v in book.levels(tmp_path).items() if not name.endswith("-fx")]
    assert kept == [level], "the level is kept as it was set, and nothing else but its rate"
    sends = []
    broker.restop = lambda *a: sends.append(a)  # type: ignore[method-assign]
    restop.move(tmp_path, broker, before)  #: the step run again
    assert sends == [], "a stop already under its fill is not moved again"


def test_a_fill_a_hundred_times_the_last_close_never_sets_its_stop(tmp_path: Path) -> None:
    bars = _bars("900")
    broker = Pretend({LINE: bars}, {})
    broker.open(DAYS[21])
    before = {LINE: bars[:21]}
    day.trade(tmp_path, before, broker, ROOM, DAYS[21], POUNDS)
    assert broker.fills()[-1].price >= 900, "the planted pence-as-pounds fill"
    restop.move(tmp_path, broker, before, day=DAYS[21])  #: a pass with no bars for it
    restop.move(tmp_path, broker, before, before, day=DAYS[21])
    level = broker.resting_stops()["A"][1]
    assert level == Decimal("8.1"), "the stop followed a price in the wrong unit"
    said = [b.reason for row in halt.morning(tmp_path, DAYS[21]).values() for b in row]
    assert any("A" in words and "unit" in words for words in said), "the line was not named"


def test_a_thin_line_is_bought_to_one_percent_of_its_traded_pounds(tmp_path: Path) -> None:
    """SIZ-10 through the day: bars trading 100 shares a day cap the buy at 1% of ~20,000 pounds."""
    thin = tuple(Bar(b.day, b.open, b.high, b.low, b.close, 100) for b in _bars("9"))
    broker = Pretend({LINE: thin}, {})
    broker.open(DAYS[21])
    day.trade(tmp_path, {LINE: thin[:21]}, broker, ROOM, DAYS[21], POUNDS)
    assert 0 < book.positions(tmp_path)["A"] * 9 <= Decimal("0.01") * 20_000


def test_a_stops_row_for_a_line_sold_to_nothing_is_history_and_never_sent(tmp_path: Path) -> None:
    """R-RUNNER-512: stops.csv is a history of levels by buy, not a register of live stops; a
    row whose line the broker holds at 0 is never placed or moved (a stop on nothing is a short)."""
    (tmp_path / book.STOPS).write_text("stop,level\n1-stop,8.1\n", encoding="utf-8")
    broker = Pretend({LINE: _bars("9")}, {})
    sends: list[object] = []
    broker.restop = lambda *a: sends.append(a)  # type: ignore[method-assign]
    assert restop.move(tmp_path, broker, [LINE]) == {} and sends == []
    assert broker.resting_stops() == {}, "no stop was rested on a line held at 0"
    assert book.levels(tmp_path) == {"1-stop": Decimal("8.1")}, "the history is left as it was"


def test_a_zoo_held_lines_stop_is_moved_on_the_zoo_side_and_a_desks_on_the_desks(
    tmp_path: Path,
) -> None:
    """Two sides rest apart (zoo-own-side): each level goes to its buy's side."""
    fills = [
        Fill("x-1", "d-zoo_a-1", "A", 5, Decimal(10), DAYS[0]),
        Fill("x-2", "d-rule-1", "B", 5, Decimal(10), DAYS[0]),
    ]
    book_parts.keep(tmp_path / book.LEDGER, [book.COLUMNS, *map(astuple, fills)])
    broker = Mock()
    broker.sides.return_value = [[("B", 5)], [("A", 5)]]  #: the desk's, the zoo's
    lines = [LINE, Line("B", "LSE", "GBP", 1)]
    assert restop.move(tmp_path, broker, lines) == {"A": Decimal(9), "B": Decimal(9)}
    sides = {c.args[0]: c.args[2:] for c in broker.restop.call_args_list}
    assert sides == {"A": (True,), "B": ()}


def test_a_buy_whose_side_rests_no_stop_is_left_and_every_other_line_still_moves(
    tmp_path: Path,
) -> None:
    """IDTL, 4 Dec 14:40: the zoo's one share was guarded by a stop on the desk's side, so the
    zoo side had none to move, and asking it stopped every line's day. A side with no stop of
    its own resting is left to the day's list; the other lines' stops still move."""
    fills = [
        Fill("x-1", "d-zoo_a-1", "A", 1, Decimal(10), DAYS[0]),
        Fill("x-2", "d-rule-1", "B", 5, Decimal(10), DAYS[0]),
    ]
    book_parts.keep(tmp_path / book.LEDGER, [book.COLUMNS, *map(astuple, fills)])
    broker = Mock()
    broker.stops.return_value = [("A", 1), ("B", 5)]  #: both sides, as one list
    broker.sides.return_value = [[("A", 1), ("B", 5)], []]  #: A's stop is the desk's
    lines = [LINE, Line("B", "LSE", "GBP", 1)]
    assert restop.move(tmp_path, broker, lines) == {"B": Decimal(9)}
    assert [c.args for c in broker.restop.call_args_list] == [("B", Decimal(9))]


def test_a_held_line_missing_from_lines_is_named_and_every_other_stop_moves(
    tmp_path: Path,
) -> None:
    """Pattern 20: a held line the list no longer names is one fault on the round's answers, its
    stop left where the broker holds it, named once however often the step runs; the other line's
    stop still moves. With no round to name it in, it is said by name once the rest have moved."""
    fills = [
        Fill("x-1", "d-rule-1", "A", 5, Decimal(10), DAYS[0]),
        Fill("x-2", "d-rule-2", "B", 5, Decimal(10), DAYS[0]),
    ]
    book_parts.keep(tmp_path / book.LEDGER, [book.COLUMNS, *map(astuple, fills)])
    broker = Mock()
    broker.sides.return_value = [[("A", 5), ("B", 5)], []]
    b, told = Line("B", "LSE", "GBP", 1), list[book.Sent]()
    flat = {b: [Bar(DAYS[0], *(Decimal(10),) * 4, 10**7)]}
    for _ in range(2):
        moved = restop.move(tmp_path, broker, [b], flat, ROOM, told, DAYS[0])
    assert moved == {} and [c.args for c in broker.restop.call_args_list] == [("B", Decimal(9))]
    assert [(s.order_id, s.blocker) for s in told] == [("d-rule-1-stop", Blocker.UNREAD)]
    assert "A: held but no longer in LINES" in str(told[0].reason)
    with pytest.raises(ValueError, match="A: held but no longer in LINES"):
        restop.move(tmp_path, broker, [b])


def test_a_zoo_buy_sent_with_its_rules_level_keeps_it_through_its_first_restop(
    tmp_path: Path,
) -> None:
    """money-zoo-stops: from the send, never planted: the level the zoo buy rests at is the one
    restop keeps while it is under the fill, never loosened to the 10% floor."""
    bars = [Bar(DAYS[0], *(Decimal(10),) * 4, 10**7)]
    broker = Pretend({LINE: bars}, {})
    broker.open(DAYS[0])
    order = Order("d-zoo_a-1", LINE, 1, Decimal(10), Decimal(1), Decimal("9.6"), session=DAYS[0])
    book.record_rates(tmp_path, DAYS[0], POUNDS)
    book.send(tmp_path, broker, order, ROOM)
    assert book.levels(tmp_path)["d-zoo_a-1-stop"] == Decimal("9.6"), "kept at the send"
    assert restop.move(tmp_path, broker, [LINE]) == {}
    assert broker.resting_stops(True)["A"][1] == Decimal("9.6")


def test_a_stop_an_old_trail_raised_is_never_lowered_to_the_fill_and_a_plain_one_is(
    tmp_path: Path,
) -> None:
    """His 22 Dec ruling: no stop is raised any more, but one an old trail raised (`<id>-trail`) is
    left where it is, never lowered to 10% under the fill; a stop with no such mark is moved."""
    fills = [Fill("x-1", "d-rule-1", "A", 5, Decimal(10), DAYS[0])]
    book_parts.keep(tmp_path / book.LEDGER, [book.COLUMNS, *map(astuple, fills)])
    broker = Mock()
    broker.sides.return_value = [[("A", 5)], []]
    bars = {LINE: [Bar(DAYS[0], *(Decimal(10),) * 4, 10**7)]}
    levels = [book.LEVELS, ("d-rule-1-stop", Decimal(12))]
    book_parts.keep(tmp_path / book.STOPS, [*levels, ("d-rule-1-trail", Decimal(12))])
    assert restop.move(tmp_path, broker, [LINE], bars) == {} and not broker.restop.called
    book_parts.keep(tmp_path / book.STOPS, levels)
    assert restop.move(tmp_path, broker, [LINE], bars) == {"A": Decimal(9)}


def test_a_link_lost_moving_one_lines_stop_names_that_line_and_every_other_stop_moves(
    tmp_path: Path,
) -> None:
    """Pattern 20: a gateway blip (2110) while A's stop moves keeps no level for A, names A's stop
    once on the round's answers, and B's stop still moves; with no round it is raised after."""
    fills = [
        Fill("x-1", "d-rule-1", "A", 5, Decimal(10), DAYS[0]),
        Fill("x-2", "d-rule-2", "B", 5, Decimal(10), DAYS[0]),
    ]
    book_parts.keep(tmp_path / book.LEDGER, [book.COLUMNS, *map(astuple, fills)])
    (tmp_path / book.STOPS).write_text("stop,level\nd-rule-2-stop,8\n", encoding="utf-8")
    broker = Mock()
    broker.sides.return_value = [[("A", 5), ("B", 5)], []]
    broker.restop.side_effect = [None] + [Disconnected("the gateway says 2110")] * 3
    flat = {
        ln: [Bar(DAYS[0], *(Decimal(10),) * 4, 10**7)] for ln in (LINE, Line("B", "LSE", "GBP", 1))
    }
    told = list[book.Sent]()
    moves = [restop.move(tmp_path, broker, flat, None, ROOM, told) for _ in range(2)]
    assert moves == [{"A": Decimal(9)}, {}] and "d-rule-1-stop" in book.levels(tmp_path)
    assert book.levels(tmp_path)["d-rule-2-stop"] == 8 and "d-rule-2-risk" not in book.levels(
        tmp_path
    ), "a stop not moved keeps its first level and no R is measured by it"
    assert [(s.order_id, s.blocker) for s in told] == [("d-rule-2-stop", Blocker.BROKER)]
    assert "2110" in str(told[0].reason)
    with pytest.raises(ValueError, match="2110"):
        restop.move(tmp_path, broker, flat)


def test_a_held_line_that_splits_two_for_one_has_its_stop_halved_and_is_not_sold(
    tmp_path: Path,
) -> None:
    """money-split-moves-the-stop: a recorded split after the buy divides the stop (a ratio of 0.5
    is two for one, as the store reads it) once, and an unsplit line's stop is left alone."""
    other = Line("B", "LSE", "GBP", 1)
    split = Line("A", "LSE", "GBP", 1, splits=frozenset({(DAYS[22], Decimal("0.5"))}))
    fills = [Fill("x-1", "d-rule-1", "A", 5, Decimal(10), DAYS[0])]
    fills += [Fill("x-2", "d-rule-2", "B", 5, Decimal(10), DAYS[0])]
    book_parts.keep(tmp_path / book.LEDGER, [book.COLUMNS, *map(astuple, fills)])
    book_parts.keep(
        tmp_path / book.STOPS,
        [book.LEVELS, ("d-rule-1-stop", Decimal(9)), ("d-rule-2-stop", Decimal(9))],
    )
    broker = Mock()
    broker.sides.return_value = [[("A", 5), ("B", 5)], []]
    flat = [Bar(on, *(Decimal(10),) * 4, 10**7) for on in DAYS[:22]]
    bars = [*flat, Bar(DAYS[22], *(Decimal(5),) * 4, 2 * 10**7)]
    adjusted = [Bar(b.day, b.open / 2, b.high / 2, b.low / 2, b.close / 2, b.volume) for b in flat]
    seen = {split: [*adjusted, bars[-1]], other: [*flat, Bar(DAYS[22], *(Decimal(10),) * 4, 10**7)]}
    restop.move(tmp_path, broker, [split, other], seen)
    broker.restop.assert_called_once_with("A", Decimal("4.5"))
    assert book.levels(tmp_path)["d-rule-1-stop"] == Decimal("4.5")
    assert book.levels(tmp_path)["d-rule-2-stop"] == Decimal(9)
    assert restop.move(tmp_path, broker, [split, other], seen) == {}, "once"
    assert broker.restop.call_count == 1
    broker.sell.assert_not_called()


def test_a_three_for_two_split_leaves_the_nine_shares_the_broker_holds_never_eight() -> None:
    """A ratio kept to four places is not exact: six shares are nine after it, not 8.99."""
    line = Line("A", "LSE", "GBP", 1, splits=frozenset({(DAYS[22], Decimal("0.6667"))}))
    bars = {line: [Bar(DAYS[22], Decimal(5), Decimal(5), Decimal(5), Decimal(5), 1)]}
    held = {"d-rule-1": ("A", 6, Decimal(9), DAYS[0])}
    now = restop._split_held(Path(), Mock(), {}, held, {"A": line}, bars, Mock())
    assert now["d-rule-1"][1] == 9


def test_the_desks_trail_is_the_one_unrounded_trail_floored_onto_the_grid(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """money-trail-one-unrounded-sum (pattern 8's twin of 22 Dec): the trail before the price grid
    is one sum, `restop.trailed`; the desk's chandelier is that sum floored onto the grid, and the
    replay of a trail raised before trails kept the grid reads the same sum, typing none itself."""
    days = venues.sessions("LSE", date(2025, 1, 6), date(2025, 2, 28))[:23]
    line = Line("A", "LSE", "GBP", 1)
    flat = [Bar(on, *(Decimal(10),) * 4, 10**7) for on in days[:22]]
    up = [*flat, Bar(days[22], Decimal(10), Decimal(11), Decimal(10), Decimal(11), 10**7)]
    buy = Fill("x-1", "d-rule-1", "A", 5, Decimal(10), days[0])
    before = date(2026, 12, 7)  #: the day before trails kept the price grid
    rules = simcity_fills.Rules(lock=date.max, grid=date(2026, 12, 8))
    whole = restop.trailed(line, up, days[0])
    assert whole is not None
    assert Decimal("10.8636") < whole < Decimal("10.8637"), "11 less 3 x a range of 1 in 22"
    assert restop.chandelier(line, up, days[0]) == whole.quantize(PLACES, ROUND_FLOOR)
    assert simcity_fills._levels(buy, line, up, before, Decimal(9), rules) == [whole]
    planted = Decimal("10.90001")  #: a sum only the one home can have given
    monkeypatch.setattr(restop, "trailed", lambda *_: planted)
    assert restop.chandelier(line, up, days[0]) == Decimal("10.9000"), "the desk floors that sum"
    assert simcity_fills._levels(buy, line, up, before, Decimal(9), rules) == [planted]
    assert simcity_fills._levels(buy, line, up, date(2026, 12, 8), Decimal(9), rules) == [
        Decimal("10.9000")
    ], "from the grid's day the replay reads the desk's floored trail"


def test_a_holding_of_the_five_sells_no_third_and_trails_no_stop(tmp_path: Path) -> None:
    """His 22 Dec ruling (root-blocker row 539): 'as we are in a purely test phase then let the
    strategies run faithfully'. Bought 9 at 10 by each of the five, a stop at 9 (R = 1); closes
    of 11 and 12 pass +1R and +2R. The desk sells no third, raises no stop, and the stop the
    holding has stays resting where it is, for every share."""
    from dataclasses import replace

    from desk import strategy
    from desk.orders import Order

    days = venues.sessions("LSE", date(2025, 1, 6), date(2025, 2, 28))[:23]
    line, room, pounds = Line("A", "LSE", "GBP", 1), Settings(Decimal(10_000)), {"GBP": Decimal(1)}
    rows = (("10", "10", "10"), ("10", "11", "11"), ("11.5", "12", "12"), ("12.5", "12", "12"))
    bars = [
        Bar(days[i], Decimal(o), Decimal(max(o, c)), Decimal(lo), Decimal(c), 10**7)
        for i, (o, c, lo) in enumerate(rows)
    ]
    assert len(strategy.STRATEGIES) == 5
    for name in strategy.STRATEGIES:
        root, broker = tmp_path / name, Pretend({line: bars}, {})
        root.mkdir()
        book.record_rates(root, days[0], pounds)
        broker.open(days[0])
        buy = Order(f"{days[0]:%Y%m%d}-{name}-A", line, 9, Decimal(10), Decimal(1), Decimal(9))
        book.send(root, broker, replace(buy, session=days[0]), room)
        told: list[book.Sent] = []
        for i in (0, 1, 2, 3):
            if i:
                broker.open(days[i])
            restop.move(root, broker, [line], {line: bars[:i]}, room, told, days[i - 1])
            book.collect(root, broker, [line], room)
        assert book.positions(root) == {"A": 9}, f"{name}: the desk sold a third no author set"
        assert broker.resting_stops()["A"] == (9, Decimal(9)), f"{name}: its stop was moved"
        assert told == [], f"{name}: {told}"


def _held_through(tmp_path: Path, closes: list[int]) -> tuple[dict[str, int], tuple[int, Decimal]]:
    """Nine bought at 10 with a stop at 9, then each close given, a round of stops after each."""
    from dataclasses import replace

    from desk.orders import Order

    days = venues.sessions("LSE", date(2025, 1, 6), date(2025, 3, 28))[: len(closes) + 1]
    line, room = Line("A", "LSE", "GBP", 1), Settings(Decimal(10_000))
    bars = [
        Bar(d, Decimal(c), Decimal(c + 1), Decimal(c), Decimal(c), 10**7)
        for d, c in zip(days, closes, strict=False)
    ]
    broker = Pretend({line: bars}, {})
    book.record_rates(tmp_path, days[0], {"GBP": Decimal(1)})
    broker.open(days[0])
    buy = Order(f"{days[0]:%Y%m%d}-rsi2_pullback-A", line, 9, Decimal(10), Decimal(1), Decimal(9))
    book.send(tmp_path, broker, replace(buy, session=days[0]), room)
    for i in range(1, len(closes)):
        broker.open(days[i])
        restop.move(tmp_path, broker, [line], {line: bars[:i]}, room, [], days[i - 1])
        book.collect(tmp_path, broker, [line], room)
    return book.positions(tmp_path), broker.resting_stops()["A"]


def test_a_held_lines_stop_ratchets_up_to_the_chandelier_and_never_down(tmp_path: Path) -> None:
    """RETIRED by his 22 Dec 'let the strategies run faithfully' (the box money-stop-ratchet is
    ticked by this name): a line far past its 22 bars and 3 ATR over its buy still rests its first
    stop, never raised, never lowered."""
    assert _held_through(tmp_path, [10] * 24 + [14, 18, 22, 20]) == ({"A": 9}, (9, Decimal(9)))


def test_a_stop_locks_half_the_gain_at_five_per_cent_up_and_three_quarters_at_ten_and_never_falls(
    tmp_path: Path,
) -> None:
    """RETIRED by his 22 Dec (the box money-stop-locks-the-gain is ticked by this name): a close
    5% and then 10% over the buy locks no gain; the first stop rests."""
    assert _held_through(tmp_path, [10, 10, 11, 12, 11]) == ({"A": 9}, (9, Decimal(9)))
