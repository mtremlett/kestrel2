"""The signals the desk did not take, with what their lines did after (R-PAPER-41, MSG-13)."""

from datetime import date
from decimal import Decimal
from pathlib import Path

from desk import book, missed
from desk.book import Sent
from desk.halt import Blocker
from desk.lines import Line
from desk.store import Bar

MON, TUE, FRI = date(2026, 12, 7), date(2026, 12, 8), date(2026, 12, 11)


def _bar(day: date, close: str) -> Bar:
    return Bar(day, Decimal(close), Decimal(close), Decimal(close), Decimal(close), 1000)


def _signal(root: Path, oid: str, symbol: str, day: date, close: str, answer: Sent) -> None:
    made = book.intend(root, oid, ("trend", symbol, day), _bar(day - (TUE - MON), close))
    book.chain(root, made, answer)


def test_a_refused_buy_is_named_with_its_lines_later_move_and_a_filled_one_never(
    tmp_path: Path,
) -> None:
    """A GATE-refused buy whose line rose from 10 to 11 is named with +10%; a filled signal of
    the same day, a refused one of another day and one on a line not read are never named."""
    gate = Sent("a", 0, "too big", Blocker.GATE, 5)
    _signal(tmp_path, "a", "A", TUE, "10", gate)
    _signal(tmp_path, "b", "B", TUE, "20", Sent("b", 3, None, None, 3))
    _signal(tmp_path, "c", "A", FRI, "11", Sent("c", 0, "halted", Blocker.HALT))
    _signal(tmp_path, "d", "GONE", TUE, "5", Sent("d", 0, "halted", Blocker.HALT))
    a, b = Line("A", "LSE", "GBP", 1), Line("B", "LSE", "GBP", 1)
    archive = {a: [_bar(MON, "10"), _bar(FRI, "11")], b: [_bar(MON, "20"), _bar(FRI, "30")]}
    named = missed.missed(tmp_path, TUE, archive, FRI)
    assert named == (
        missed.Missed("a", "trend", "A", TUE, Blocker.GATE, Decimal(10), Decimal(11), Decimal(10)),
    )


def test_a_refused_signal_whose_line_has_no_bar_after_its_session_is_left_out(
    tmp_path: Path,
) -> None:
    """A GATE-refused buy whose line's last bar is its own session (or older) is never named at
    0%; one whose line rose the next day still is."""
    gate = Sent("a", 0, "too big", Blocker.GATE, 5)
    _signal(tmp_path, "a", "A", TUE, "10", gate)
    _signal(tmp_path, "b", "B", TUE, "10", Sent("b", 0, "too big", Blocker.GATE, 5))
    _signal(tmp_path, "c", "C", TUE, "10", Sent("c", 0, "too big", Blocker.GATE, 5))
    lines = [Line(s, "LSE", "GBP", 1) for s in "ABC"]
    archive = {
        lines[0]: [_bar(TUE, "10")],
        lines[1]: [_bar(MON, "10")],
        lines[2]: [_bar(TUE, "10"), _bar(FRI, "11")],
    }
    named = missed.missed(tmp_path, TUE, archive, FRI)
    assert [(m.symbol, m.move) for m in named] == [("C", Decimal(10))]


def test_the_weeks_refused_signals_are_counted_by_rule_with_how_each_rules_lines_then_did(
    tmp_path: Path,
) -> None:
    """Two buys the gate refused (+10% and +30%) and one refused for no bar (-10%): each rule
    has its count and average move, and the one that is a data fault is named as that. A signal
    with no later bar is still counted, and said to be outside its rule's average."""
    for oid, symbol, blocker in (
        ("a", "A", Blocker.GATE),
        ("b", "B", Blocker.GATE),
        ("c", "C", Blocker.UNREAD),
    ):
        _signal(tmp_path, oid, symbol, TUE, "10", Sent(oid, 0, "no", blocker, 5))
    archive = {
        Line(s, "LSE", "GBP", 1): [_bar(MON, "10"), _bar(FRI, c)]
        for s, c in (("A", "11"), ("B", "13"), ("C", "9"))
    }
    told = missed.by_rule(tmp_path, (TUE,), archive, FRI)
    assert told == (
        "UNREAD (a data fault): 1 refused, their lines then moved -10.0%",
        "GATE: 2 refused, their lines then moved +20.0%",
    )
    _signal(tmp_path, "d", "GONE", TUE, "10", Sent("d", 0, "no", Blocker.GATE, 5))
    _signal(tmp_path, "e", "GONE", TUE, "10", Sent("e", 0, "no", Blocker.HALT))
    assert missed.by_rule(tmp_path, (TUE,), archive, FRI)[1:] == (
        "HALT: 1 refused, no later bar to measure",
        "GATE: 3 refused, their lines then moved +20.0% (2 of 3 measured)",
    )
