"""A ticket whose strategy was judged again to the same answer is bought (RB-1203)."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

import pytest
from test_tickets import DAYS, ID, Home

from desk import strategy, tickets

RUNGS = {"costs": [True, 3817.287178, 0.0], "luck": [False, 0.984585, 3.16]}
MADE: Mapping[str, object] = {
    "strategy": "dual-momentum",
    "verdict": "paper trial",
    "rungs": RUNGS,
    "ladder": "e3ab",
    "row": "1f0c",
    "told": {"gain": 0.0327},
    "judged": "2025-11-10",
}
ALIKE = {
    "rungs": {"costs": [True, 3817.287179, 0.0], "luck": [False, 0.984586, 3.17]},
    "told": {"gain": 0.0328, "evidence": "UNPROVEN"},
    "judged": "2025-11-11",
}
CHANGED: tuple[Mapping[str, object], ...] = (
    {"verdict": "refused"},
    {"ladder": "ffd9"},
    {"row": "9d2a"},
    {"rungs": RUNGS | {"luck": [True, 3.2, 3.16]}},
    {"rungs": {"costs": RUNGS["costs"]}},
    {"rungs": RUNGS | {"crash": [True, 0.03, 0.2]}},
)


def _home(data: Path, newer: Mapping[str, object]) -> Home:
    """Tuesday morning: a trial handed at Monday's close, then judged again overnight."""
    data.mkdir()
    home = Home(data)
    home.answer(MADE, {**MADE, **newer})
    home.hand(DAYS[0], (MADE, "paper trial", ["SGLN"]))
    assert tickets.handed(home.root).newest["dual momentum"] == {**MADE, **newer}
    home.ready(DAYS[1])
    home.broker.open(DAYS[1])
    return home


def test_a_ticket_judged_again_to_the_same_answer_is_bought_and_a_changed_one_is_not(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(strategy, "STRATEGIES", {})
    for n, newer in enumerate(CHANGED):
        home = _home(tmp_path / str(n), newer)
        (said,) = home.round(DAYS[1])
        assert said.filled == 0
        assert "its newest answer is not the one its ticket was made on" in str(said.reason)
        assert list(home.broker.submitted()) == []
    home = _home(tmp_path / "alike", ALIKE)
    (bought,) = home.round(DAYS[1])
    assert (bought.order_id, bought.filled, bought.blocker) == (ID, 1, None), bought.reason
    assert dict(home.broker.stops()) == {"SGLN": 1}
