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


def test_a_port_no_server_can_have_is_refused_when_the_door_is_made() -> None:
    for port in ("0", "70000"):
        with pytest.raises(ValueError, match="SMTP_PORT"):
            smtp({**ENV, "SMTP_PORT": port})
    assert callable(smtp({**ENV, "SMTP_PORT": "465"}))


def test_the_environment_gives_an_email_door_only_when_its_settings_are_set() -> None:
    with pytest.raises(ValueError, match="SMTP_HOST.*SMTP_PORT.*SMTP_USER.*SMTP_PASS.*SMTP_TO"):
        smtp({})  # no SMTP_ setting: refused, every one by name
    with pytest.raises(ValueError, match="no SMTP_PORT.*SMTP_USER.*SMTP_PASS.*SMTP_TO"):
        smtp({"SMTP_HOST": "smtp.example.test"})  # one set: the four missing, by name
    assert callable(smtp(ENV))
