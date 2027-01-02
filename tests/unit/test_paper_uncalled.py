"""Two steps nothing ran are gone; the email door and the stops the desk runs stay."""

from __future__ import annotations

import pytest

from desk import messenger_parts, paper


def test_the_two_steps_nothing_runs_are_gone_and_what_the_desk_runs_stays() -> None:
    assert not hasattr(messenger_parts, "email_door"), "the unused email door rule is still here"
    assert not hasattr(paper, "stops_of"), "the unused list of one side's stops is still here"
    with pytest.raises(ValueError, match="SMTP_HOST"):
        messenger_parts.smtp({})
    assert paper.DESK != paper.ZOO_CLIENT, "the two sides' stops are told apart by client"
