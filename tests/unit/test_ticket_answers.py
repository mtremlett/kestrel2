"""Why a paper ticket is not bought has one home, desk.ticket_answers, which the round asks."""

from __future__ import annotations

import importlib
import importlib.util
from pathlib import Path

import pytest
from test_tickets import DAYS, Home, _ready

from desk import strategy, tickets
from desk.halt import Blocker


def test_the_round_asks_one_home_why_a_ticket_is_not_bought(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A reason planted in the home, for one ticket (unlike) and for the round (stopped), is the
    one the buy is refused in."""
    assert importlib.util.find_spec("desk.ticket_answers"), "the reasons have no home of their own"
    answers = importlib.import_module("desk.ticket_answers")
    monkeypatch.setattr(strategy, "STRATEGIES", {})
    for asked in ("unlike", "stopped"):
        data = tmp_path / asked
        data.mkdir()
        home = _ready(Home(data))
        with monkeypatch.context() as planted:
            words = (f"planted by {asked}", Blocker.GATE)
            planted.setattr(answers, asked, lambda *_a, _w=words, **_k: _w)
            (said,) = home.round(DAYS[1])
        assert (said.filled, said.blocker) == (0, Blocker.GATE)
        assert f"planted by {asked}" in str(said.reason)
        assert list(home.broker.submitted()) == []
    names = ("_unlike", "_stopped", "_unready", "_unpriced", "_newest", "_ticket")
    homes = {getattr(tickets, n).__module__ for n in names if hasattr(tickets, n)}
    assert homes <= {answers.__name__}, "a reason, or the file's reading, is still in the round"
