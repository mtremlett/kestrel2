"""A shadow desk: its own steps on a pretend account, never a connection to the paper port."""

from __future__ import annotations

import socket
from dataclasses import replace
from datetime import timedelta
from pathlib import Path

import pytest
from test_running import MON, _desk

from desk import paper, rehearse


def test_a_shadow_desk_lives_an_hour_and_never_opens_a_connection_to_the_paper_port(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Root-blocker row 578: a shadow order can never reach the paper port."""
    opened: list[object] = []

    def planted(address: object, *_args: object, **_kwargs: object) -> socket.socket:
        opened.append(address)
        raise OSError("planted: a shadow desk dialled the paper port")

    monkeypatch.setattr(socket, "create_connection", planted)
    desk, _post = _desk(tmp_path)
    shadow = replace(desk, door=paper.Door(paper.DESK, shadow=True))
    start = MON.replace(hour=9, minute=0, second=0, microsecond=0)
    lived = rehearse.lived(shadow, start, start + timedelta(hours=1))
    assert lived.steps == 12
    assert opened == [], f"a shadow desk dialled {opened}"
    with pytest.raises(paper.Shadow, match="shadow"):
        paper.read(paper.Door(paper.DESK, shadow=True))
    assert opened == []
