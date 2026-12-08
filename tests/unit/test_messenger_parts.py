"""The email door is made from the desk's environment, its settings judged once on entry."""

from __future__ import annotations

import pytest

from desk.messenger_parts import smtp

ENV = {
    "SMTP_HOST": "smtp.example.test",
    "SMTP_PORT": "587",
    "SMTP_USER": "desk@example.test",
    "SMTP_PASS": "not-a-real-password",
    "SMTP_TO": "him@example.test",
}


def test_a_port_that_is_no_number_is_refused_when_the_door_is_made() -> None:
    with pytest.raises(ValueError, match="SMTP_PORT"):
        smtp({**ENV, "SMTP_PORT": "five-eight-seven"})  # refused here, never at the first send
    assert callable(smtp(ENV))  # a numeric port makes the door
