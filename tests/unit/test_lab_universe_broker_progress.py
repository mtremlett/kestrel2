"""The night's broker pass says how far it has got."""

from collections.abc import Sequence
from datetime import date

import pytest

from desk import history
from desk.lines import Line
from desk.store import Answer, Refused
from lab import universe, universe_broker


def test_the_broker_pass_says_how_many_lines_are_done_of_how_many_as_it_goes(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Each conversation's count is in the log before the next begins, and the last one's after."""
    lines = universe.SP500[: history.MOST * 3]
    heard: list[str] = []

    def broker(batch: Sequence[Line], _: date) -> dict[Line, Answer]:
        heard.append(capsys.readouterr().out)
        return {line: Refused("no data") for line in batch}

    universe_broker.asked(date(2026, 11, 13), lines, broker)
    heard.append(capsys.readouterr().out)
    done = (history.MOST * n for n in (1, 2, 3))
    assert heard == ["", *(f"broker: {n} of {len(lines)} lines asked\n" for n in done)]
