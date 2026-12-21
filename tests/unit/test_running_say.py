"""One message that cannot be made or sent holds back no other."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import Mock

import pytest
from test_running import MON, _desk

from desk import gateway, messenger, running
from desk.running_notes import _note


def test_a_message_that_cannot_be_made_is_an_error_and_every_other_message_is_still_told(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    ready, now = gateway.Known(gateway.State.READY, "ready"), MON.replace(hour=9, minute=5)
    root = tmp_path / "one"
    root.mkdir()
    desk, post = _desk(root)
    unread = Mock(side_effect=ValueError("the day's record cannot be read"))
    monkeypatch.setattr(messenger, "morning", unread)
    _note(root, now, "go flat", "3 shares sold")
    with pytest.raises(ValueError, match="cannot be read"):
        running._say(desk, now, ready)
    told = [call.args[0] for call in post.call_args_list]
    assert "3 shares sold" in told, "what the desk did was not told: another message had failed"

    root = tmp_path / "two"
    root.mkdir()
    desk, post = _desk(root)
    post.side_effect = messenger.Undelivered("his phone's door is shut")
    for n in range(5):
        _note(root, now, f"thing {n}", f"thing {n} done")
    with pytest.raises((messenger.Undelivered, ValueError)):
        running._say(desk, now, ready)
    assert post.call_count <= 2, "a shut door was knocked on for every message owed"
