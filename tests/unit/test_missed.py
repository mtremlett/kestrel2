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


def test_every_part_of_the_missed_signals_is_asked_for_by_the_desk_or_the_lab() -> None:
    """No part the module offers is kept for its own tests alone (RB-1208)."""
    home = Path(missed.__file__)
    offered = {
        node.name
        for node in ast.parse(home.read_text(encoding="utf-8")).body
        if isinstance(node, ast.FunctionDef) and not node.name.startswith("_")
    }
    asked: set[str] = set()
    for folder in (home.parent, home.parents[1] / "lab"):
        for path in sorted(folder.rglob("*.py")):
            text = path.read_text(encoding="utf-8")
            if path == home or "missed" not in text:
                continue
            for node in ast.walk(ast.parse(text)):
                if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
                    asked |= {node.attr} if node.value.id == "missed" else set()
                elif isinstance(node, ast.ImportFrom) and node.module == "desk.missed":
                    asked |= {name.name for name in node.names}
    assert offered, "the module offers nothing: this test reads the wrong file"
    assert offered <= asked, f"asked for by tests alone: {sorted(offered - asked)}"
