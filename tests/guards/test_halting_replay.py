"""A CHECK THAT CAN HALT BUYING MEETS REAL DATA BEFORE IT MERGES (RB-361). On 21 Dec 2026 a new
one met it first in the live 07:15 pre-flight and gave a false red."""

from __future__ import annotations

import inspect
from types import ModuleType

import pytest

from desk import audit, collector, command, listing
from lab import halting_replay

#: The checks of the machine's state now, with no dated past. No other may go unreplayed.
NO_PAST = {"his phone", "the code", "the lines' checksums"}
ANSWER = "KESTREL2_DATA=<data folder> python -m lab.halting_replay --record, then explain each RED"


def test_every_halting_check_has_its_answer_on_real_sessions_recorded() -> None:
    """Each check the pre-flight halts buying on has its answer for the store's last 20 held
    sessions in lab/halting_replays.json, given by the code as it is, each RED explained."""
    assert set(halting_replay.LIVE_ONLY) == NO_PAST
    wrong = halting_replay.faults(halting_replay.recorded())
    assert not wrong, f"{'; '.join(wrong)}. Run {ANSWER}."


def test_the_replay_asks_the_function_the_preflight_asks() -> None:
    """A check moved to another function under its old name is not the one replayed."""
    asked = inspect.getsource(command.preflight)
    for name, replay in halting_replay.REPLAYS.items():
        assert replay.code()[0].__name__ in asked, f"{name}: the pre-flight asks another function"


def test_a_halting_check_registered_with_no_replay_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The guard driven: a new halting name with no replay, then a changed limit, each named."""
    kept = halting_replay.recorded()
    monkeypatch.setattr(command, "REDS", (*command.REDS, "a new check: Broken"))
    assert halting_replay.faults(kept) == ["a new check: no recorded replay answer"]
    monkeypatch.undo()
    kept[command.CANARY]["code"] = "another"
    assert halting_replay.faults(kept) == [
        f"{command.CANARY}: its code is not the code the replay asked"
    ]


@pytest.mark.parametrize(
    ("home", "name"),
    [
        (audit, "canary"),
        (audit, "_close_of"),
        (collector, "prices"),
        (collector, "_priced"),
        (listing, "units"),
    ],
)
def test_a_changed_step_of_the_canary_is_refused_until_it_is_replayed(
    home: ModuleType, name: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """RB-362: the unit a price is turned by, and its refusal, can turn the canary RED as its own
    code can. A planted change to any one step fails the guard."""

    def planted() -> None:
        """Another body than the one replayed."""

    kept = halting_replay.recorded()
    monkeypatch.setattr(home, name, planted)
    assert halting_replay.faults(kept) == [
        f"{command.CANARY}: its code is not the code the replay asked"
    ]
