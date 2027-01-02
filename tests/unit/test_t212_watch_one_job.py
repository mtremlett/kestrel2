"""The Trading 212 watch has one job: a look at his account."""

from __future__ import annotations

import inspect
from pathlib import Path

from desk import t212_watch


def test_the_watch_has_one_job_and_the_answered_comparison_is_gone() -> None:
    """The comparison of two ways to move a stop was asked once and answered (RB-1148)."""
    assert t212_watch.__file__ is not None
    gone = Path(t212_watch.__file__).with_name("t212_ways.py")
    assert not gone.exists(), "the answered comparison is still in the desk"
    assert list(inspect.signature(t212_watch.main).parameters) == ["home", "env"]
