"""A second login at the broker is told as that, never as a dropped link."""

from pathlib import Path

import pytest
from test_running_say_unrecorded import _said

from desk import paper


def test_a_second_login_is_told_as_that_and_not_as_a_dropped_link(tmp_path: Path) -> None:
    answer = ["4", "2", "11", "10197", "No market data during competing live session", ""]
    with pytest.raises(ConnectionError) as got:
        paper.other(answer)
    told = _said(tmp_path, type(got.value).__name__)
    assert "another login has taken the broker session" in told, told
    assert "dropped" not in told, told
