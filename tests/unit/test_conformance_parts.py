"""Contract test of a conformance run's put-back (desk/conformance_parts.py)."""

from types import SimpleNamespace

import pytest

from desk import book, conformance_parts


def test_a_put_back_holding_a_line_the_desk_does_not_know_names_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A held share whose line has left the lists is named with its count, never a StopIteration."""
    monkeypatch.setattr(book, "collect", lambda _root, _broker: None)
    monkeypatch.setattr(book, "positions", lambda _root: {"ZZZZ": 5})
    side = SimpleNamespace(root=None, broker=SimpleNamespace(cancel=list))
    with pytest.raises(ValueError, match="ZZZZ 5 held, a line the desk does not know"):
        conformance_parts._leave(side, SimpleNamespace(rest=None))  # type: ignore[arg-type]
