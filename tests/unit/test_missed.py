"""The signals the desk did not take, with what their lines did after (R-PAPER-41, MSG-13)."""

import ast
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
    """Two buys the gate refused (+10% and +30%) and one refused for want of a price (-10%):
    the list of missed signals gives each rule its count and average move."""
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
    moves: dict[Blocker, list[Decimal]] = {}
    for m in missed.missed(tmp_path, TUE, archive, FRI):
        moves.setdefault(m.blocker, []).append(m.move)
    assert {rule: (len(got), sum(got) / len(got)) for rule, got in moves.items()} == {
        Blocker.GATE: (2, Decimal(20)),
        Blocker.UNREAD: (1, Decimal(-10)),
    }


def test_every_part_of_the_missed_signals_is_asked_for_by_the_desk_or_the_lab() -> None:
    """Each function the module offers is called by a module of the desk or the lab, never by a
    test alone; the proof a ticked card names keeps its name (Part of RB-1208)."""
    home = Path(missed.__file__)
    code = home.read_text(encoding="utf-8")
    offered = {
        part.name
        for part in ast.parse(code).body
        if isinstance(part, ast.FunctionDef) and not part.name.startswith("_")
    }
    root = home.parents[1]
    others = [p for name in ("desk", "lab") for p in (root / name).rglob("*.py") if p != home]
    asked = {
        part.attr
        for path in others
        for part in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(part, ast.Attribute)
        and isinstance(part.value, ast.Name)
        and part.value.id == "missed"
    }
    assert "missed" in offered
    assert offered - asked == set(), "offered by the missed signals, asked for by no module"
    assert len(code.splitlines()) <= 68
    old = "test_the_weeks_refused_signals_are_counted_by_rule_with_how_each_rules_lines_then_did"
    assert f"def {old}(" in Path(__file__).read_text(encoding="utf-8")
