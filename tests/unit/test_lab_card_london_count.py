"""RB-1219: one command says which London funds answer with their dividends in."""

from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars as store
from desk import venues
from desk.lines import POLLED_LINES, TAG
from desk.store import Bar
from lab import card_london, history_bars, universe


def test_the_command_counts_the_london_funds_that_answer_and_names_the_rest(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    listed = (*POLLED_LINES, *universe.UNIVERSE)
    london = {line.symbol: line for line in listed if line.venue == "LSE"}
    env = {"KESTREL2_DATA": str(tmp_path)}
    assert card_london.main([], env) == 1
    assert "could not tell" in capsys.readouterr().out
    assert not list(tmp_path.iterdir())

    days = venues.sessions("LSE", date(2023, 1, 3), date(2023, 1, 31))
    one = Decimal(100)
    bars = [Bar(day, one, one, one, one, 1000) for day in days]
    full = replace(london["EQQQ"], symbol="EQQQ" + TAG, adjusted=True)
    with store.writing(history_bars.database(tmp_path), store.Source.ARCHIVE) as opened:
        for line in (london["VUAG"], full, london["EQQQ"], london["VUSA"]):
            opened.days(line, bars)
    before = history_bars.lines(tmp_path, (*london.values(), full))

    assert card_london.main(["VUAG", "EQQQ", "VUSA"], env) == 0
    said = capsys.readouterr().out
    assert "2 of 3 London funds" in said
    assert "VUSA: no word of its dividends" in said
    assert "EQQQ:" not in said
    assert "VUAG:" not in said
    assert history_bars.lines(tmp_path, (*london.values(), full)) == before

    assert card_london.main(["HSBA"], env) == 0
    assert "HSBA is no London fund" in capsys.readouterr().out

    assert card_london.main([], env) == 0
    every = capsys.readouterr().out
    assert every.startswith("2 of ")
    assert "VUSA: no word of its dividends" in every
    assert "SGLN" in every
    assert "HSBA" not in every  # a share, not a fund
