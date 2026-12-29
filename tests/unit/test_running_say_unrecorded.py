"""An evening with today not on record names what stopped the desk (RB-572)."""

from pathlib import Path
from unittest.mock import Mock

import pytest
from test_running import MON, _desk

from desk import gateway, running_notes, running_say


def _said(root: Path, *kinds: str) -> str:
    """What two evening steps say of why today is not on record, each message a line."""
    desk, post = _desk(root)
    for kind in kinds:
        running_notes._note(root, MON, f"{running_notes.TROUBLE} {kind}", "error 2110")
    for minute in (10, 40):
        known = gateway.Known(gateway.State.READY, "ready")
        running_say._say(desk, MON.replace(hour=21, minute=minute), known)
    return "\n".join(s for c in post.call_args_list if "Why today is not" in (s := c.args[0]))


def test_an_evening_with_no_record_of_today_names_what_stopped_the_desk(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    link, other = "the broker link dropped or fell silent", "a step of the desk failed"
    head = "📅 Why today is not on record: "
    assert _said(tmp_path / "link", "Disconnected") == head + link
    assert _said(tmp_path / "other", "KeyError") == head + other
    assert _said(tmp_path / "both", "KeyError", "TimeoutError") == f"{head}{link} and {other}"
    assert not _said(tmp_path / "sound", "not readied")
    kept = Mock(records=Mock(return_value=[Mock(day=MON.date())]))
    monkeypatch.setattr(running_say, "day", kept)
    assert not _said(tmp_path / "recorded", "Disconnected")
