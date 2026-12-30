"""tickets: a strategy judged again to the same answer after its ticket was made is still bought;
one whose answer changed is not."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pytest
from test_tickets import DAYS, Home, _refused, _sound

from desk import strategy

SOUND: dict[str, Any] = {
    "strategy": "dual-momentum",
    "verdict": "paper trial",
    "ladder": "e3ababec",
    "judged": "2025-11-10",
    "rungs": {"costs": [True, 34736.6, 0.0], "luck": [False, 2.108434, 3.980154]},
}
AGAIN = SOUND | {
    "judged": "2025-11-11",
    "rungs": {"costs": [True, 34736.7, 0.0], "luck": [False, 2.108427, 3.989926]},
}
CHANGED: dict[str, Mapping[str, object]] = {
    "refused": AGAIN | {"verdict": "refused"},
    "another tier": AGAIN | {"verdict": "passed"},
    "another ladder": AGAIN | {"ladder": "493d8468"},
    "a card's rule changed since": AGAIN | {"row": "0b7e19c4"},
    "a rung now failed": AGAIN | {"rungs": AGAIN["rungs"] | {"costs": [False, -1.0, 0.0]}},
    "a rung no longer said": AGAIN | {"rungs": {"costs": [True, 34736.7, 0.0]}},
}


@pytest.fixture
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Home:
    """Tuesday morning: a paper trial handed at Monday's close to hold gold."""
    monkeypatch.setattr(strategy, "STRATEGIES", {})  #: the desk's own rules decide nothing here
    made = Home(tmp_path)
    made.answer(SOUND)
    made.hand(DAYS[0], (SOUND, "paper trial", ["SGLN"]))
    made.ready(DAYS[1])
    made.broker.open(DAYS[1])
    return made


def test_a_ticket_judged_again_to_the_same_answer_is_bought_and_a_changed_one_is_not(
    home: Home,
) -> None:
    for how, newer in CHANGED.items():
        home.answer(newer)
        _refused(home, DAYS[1], "its newest answer is not the one its ticket was made on")
        assert dict(home.broker.holdings()) == {}, how
    home.answer(AGAIN)
    (sent,) = home.round(DAYS[1])
    assert (sent.filled, sent.blocker) == (1, None), sent.reason
    _sound(home, SGLN=1)
