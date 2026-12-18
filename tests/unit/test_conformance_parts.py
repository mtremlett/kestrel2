"""Contract test of a conformance run's put-back (desk/conformance_parts.py)."""

import csv
from pathlib import Path
from types import SimpleNamespace

import pytest
import test_conformance

from desk import book, conformance, conformance_parts


def test_a_put_back_holding_a_line_the_desk_does_not_know_names_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A held share whose line has left the lists is named with its count, never a StopIteration."""
    monkeypatch.setattr(book, "collect", lambda _root, _broker: None)
    monkeypatch.setattr(book, "positions", lambda _root: {"ZZZZ": 5})
    side = SimpleNamespace(root=None, broker=SimpleNamespace(cancel=list))
    with pytest.raises(ValueError, match="ZZZZ 5 held, a line the desk does not know"):
        conformance_parts._leave(side, SimpleNamespace(rest=None))  # type: ignore[arg-type]


def test_a_kept_tape_replays_against_the_pretend_and_a_step_it_answers_otherwise_is_named(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """His 17 Dec: a kept tape's real answers are played to the pretend; a stop the real broker
    left resting where the pretend fires it is named by its step."""
    test_conformance._store(monkeypatch, test_conformance._fetch)
    run = test_conformance._plan(monkeypatch)
    words = test_conformance._pretend(run.second.quantity)
    tape = tmp_path / "tape.csv"

    def keep(said: dict[str, str]) -> None:
        with tape.open("w", newline="", encoding="utf-8") as out:
            writer = csv.writer(out)
            writer.writerow(conformance.HEAD)
            writer.writerows(("t", step, real, "", "") for step, real in said.items())

    keep(words)
    assert conformance.replay(run, tape) == []
    held = f"done; fills: none; held: VUAG {run.second.quantity}; stops: none"
    keep({**words, conformance_parts.TRIGGER: held})
    assert conformance.replay(run, tape) == [conformance_parts.TRIGGER]
