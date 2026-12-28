"""The Gateway's two lines for him are short enough to read on his phone (RB-705)."""

from __future__ import annotations

from datetime import UTC, datetime

from desk import gateway

SUNDAY = datetime(2026, 11, 15, 8, tzinfo=UTC)


def _refuse() -> None:
    raise ConnectionRefusedError


def _hang() -> None:
    raise TimeoutError


def test_the_gateways_lines_for_him_are_two_short_sentences_each() -> None:
    down = datetime(2026, 11, 16, 13, 59, tzinfo=UTC)
    login = gateway.reminder(SUNDAY)
    assert login is not None
    lines = [gateway.known(down, ask).words for ask in (_refuse, _hang)] + [login.line]
    for line in lines:
        assert len(line) <= 200, f"{len(line)} characters: {line}"
        assert "password" in line, f"it no longer says the desk keeps none: {line}"
    for line, why in zip(lines, ("its port is closed", "it said nothing for"), strict=False):
        assert line.startswith("The paper Gateway does not answer: ") and why in line, line
        assert "no order" in line.lower(), line
