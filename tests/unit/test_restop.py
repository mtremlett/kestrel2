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
from desk.broker import Fill, Pretend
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


def test_a_held_lines_stop_ratchets_up_to_the_chandelier_and_never_down(tmp_path: Path) -> None:
    """money-stop-ratchet: a held line whose high rose is re-stopped to the highest high since
    entry less 3 ATR(22), on the first round after it lands too; a fall never lowers it."""
    fills = [Fill("x-1", "d-rule-1", "A", 5, Decimal(10), DAYS[0])]
    book_parts.keep(tmp_path / book.LEDGER, [book.COLUMNS, *map(astuple, fills)])
    broker = Mock()
    broker.sides.return_value = [[("A", 5)], []]
    flat = [Bar(on, *(Decimal(10),) * 4, 10**7) for on in DAYS[:22]]
    up = [*flat, Bar(DAYS[22], Decimal(10), Decimal(11), Decimal(10), Decimal(11), 10**7)]
    trail = Decimal("10.8636")  #: 11 less 3 x one true range of 1 in 22, floored to the grid
    assert restop.move(tmp_path, broker, [LINE], {LINE: up}) == {"A": trail}
    assert book.levels(tmp_path)["d-rule-1-stop"] == trail
    down = [*up, Bar(date(2025, 3, 3), *(Decimal(9),) * 4, 10**7)]
    assert restop.move(tmp_path, broker, [LINE], {LINE: down}) == {}, "a fall never lowers the stop"
    assert restop.move(tmp_path, broker, [LINE]) == {}, "nor a round that has no bars to judge by"
    sold = [*up, Bar(date(2025, 3, 3), *(Decimal(5),) * 4, 10**7)]
    assert restop.move(tmp_path, broker, [LINE], {LINE: sold}) == {}, "a trail over the close"


def test_a_stop_locks_half_the_gain_at_five_per_cent_up_and_three_quarters_at_ten_and_never_falls(
    tmp_path: Path,
) -> None:
    """STP-03: bought 10, stop 9, a wide-range line whose chandelier is far under: a close 5% up
    moves the stop to 10.25 (half the gain), 10% up to 10.75 (three quarters);
    a fall never lowers it."""
    fills = [Fill("x-1", "d-rule-1", "A", 5, Decimal(10), DAYS[0])]
    book_parts.keep(tmp_path / book.LEDGER, [book.COLUMNS, *map(astuple, fills)])
    book_parts.keep(tmp_path / book.STOPS, [book.LEVELS, ("d-rule-1-stop", Decimal(9))])
    broker = Mock()
    broker.sides.return_value = [[("A", 5)], []]
    wide = [Bar(on, Decimal(10), Decimal(12), Decimal(8), Decimal(10), 10**7) for on in DAYS[:22]]

    def after(close: str) -> list[Bar]:
        return [*wide, Bar(DAYS[22], *(Decimal(close),) * 4, 10**7)]

    assert restop.move(tmp_path, broker, [LINE], {LINE: after("10.4")}) == {}, "under 5% up"
    assert restop.move(tmp_path, broker, [LINE], {LINE: after("10.5")}) == {"A": Decimal("10.25")}
    assert restop.move(tmp_path, broker, [LINE], {LINE: after("11")}) == {"A": Decimal("10.75")}
    assert restop.move(tmp_path, broker, [LINE], {LINE: after("10.2")}) == {}, "never lowered"
    assert book.levels(tmp_path)["d-rule-1-stop"] == Decimal("10.75")


def test_a_buy_held_before_its_r_was_kept_keeps_it_before_its_stop_rises_to_the_trail(
    tmp_path: Path,
) -> None:
    """A desk holding bought before the thirds were wired has no R kept; its first round raises
    its stop to the trail, and R is still its buy less the stop it rested, never 'no first stop'."""
    fills = [Fill("x-1", "d-rule-1", "A", 5, Decimal(10), DAYS[0])]
    book_parts.keep(tmp_path / book.LEDGER, [book.COLUMNS, *map(astuple, fills)])
    book_parts.keep(tmp_path / book.STOPS, [book.LEVELS, ("d-rule-1-stop", Decimal(9))])
    broker = Mock()
    broker.sides.return_value = [[("A", 5)], []]
    flat = [Bar(on, *(Decimal(10),) * 4, 10**7) for on in DAYS[:22]]
    up = [*flat, Bar(DAYS[22], Decimal(10), Decimal(11), Decimal(10), Decimal("10.9"), 10**7)]
    told: list[book.Sent] = []
    moved = restop.move(tmp_path, broker, [LINE], {LINE: up}, ROOM, told, DAYS[22])
    levels = book.levels(tmp_path)
    assert moved == {"A": levels["d-rule-1-stop"]} and levels["d-rule-1-stop"] > 9
    assert levels["d-rule-1-risk"] == 1 and told == []


def test_a_holding_of_the_five_sells_no_third_at_one_or_two_times_its_risk(
    tmp_path: Path,
) -> None:
    """His 22 Dec ruling: the five run faithfully. Bought 9 at 10 with a stop at 9 (R = 1), a close
    at +1R and then +2R sells no third: all nine shares are still held and nothing is sold."""
    rows = (("10", "10", "10"), ("10", "11", "11"), ("11.5", "12", "12"), ("12.5", "12", "12"))
    bars = [
        Bar(DAYS[i], Decimal(o), Decimal(max(o, c)), Decimal(lo), Decimal(c), 10**7)
        for i, (o, c, lo) in enumerate(rows)
    ]
    broker = Pretend({LINE: bars}, {})
    book.record_rates(tmp_path, DAYS[0], POUNDS)
    broker.open(DAYS[0])
    buy = Order("d-rule-1", LINE, 9, Decimal(10), Decimal(1), Decimal(9), session=DAYS[0])
    book.send(tmp_path, broker, buy, ROOM)
    restop.move(tmp_path, broker, [LINE], {LINE: bars[:0]}, ROOM, [], DAYS[0])
    book.collect(tmp_path, broker, [LINE], ROOM)
    for i in (1, 2, 3):
        broker.open(DAYS[i])
        restop.move(tmp_path, broker, [LINE], {LINE: bars[:i]}, ROOM, [], DAYS[i - 1])
        book.collect(tmp_path, broker, [LINE], ROOM)
    assert book.positions(tmp_path)["A"] == 9
    assert [f for f in book.fills(tmp_path) if f.quantity < 0] == []


def test_r_is_measured_from_the_stop_under_the_fill_not_the_signals(tmp_path: Path) -> None:
    """Signalled at 10 with a stop at 9 but filled at 12: R is 12 less the stop under the fill."""
    broker = Pretend({LINE: [Bar(DAYS[0], *(Decimal(12),) * 4, 10**7)]}, {})
    book.record_rates(tmp_path, DAYS[0], POUNDS)
    broker.open(DAYS[0])
    buy = Order("d-rule-1", LINE, 9, Decimal(10), Decimal(1), Decimal(9), session=DAYS[0])
    book.send(tmp_path, broker, buy, ROOM)
    restop.move(tmp_path, broker, [LINE], None, ROOM)
    levels = book.levels(tmp_path)
    assert levels["d-rule-1-risk"] == 12 - levels["d-rule-1-stop"] != 3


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
