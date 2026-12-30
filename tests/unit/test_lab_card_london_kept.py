"""The search job keeps a London fund that pays nothing with its traded prices as its full ones."""

from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars as store
from desk import venues
from desk.lines import TAG
from desk.store import Bar
from lab import card_board, grind, history_bars, universe


def test_the_search_job_keeps_the_gold_funds_traded_prices_as_its_full_history(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(grind, "order", lambda _: ())  # the walk itself has its own tests
    london = {line.symbol: line for line in universe.UNIVERSE if line.venue == "LSE"}
    days = venues.sessions("LSE", date(2023, 1, 3), date(2023, 3, 31))
    closes = [Decimal(100 + i) for i in range(len(days))]
    bars = [Bar(day, c, c, c, c, 1000) for day, c in zip(days, closes, strict=True)]
    with store.writing(history_bars.database(tmp_path), store.Source.ARCHIVE) as opened:
        for fund in ("SGLN", "ISF"):
            opened.days(london[fund], bars)

    assert grind.main(["0"], {"KESTREL2_DATA": str(tmp_path)}) == 0

    full = {fund: replace(london[fund], symbol=fund + TAG) for fund in ("SGLN", "ISF")}
    assert history_bars.lines(tmp_path, tuple(full.values())) == (full["SGLN"],)
    door = history_bars.Daily(history_bars.database(tmp_path), sealed=True)
    got = card_board._bars(door, "SGLN", True)
    assert [(bar.day, bar.close) for bar in got] == [(bar.day, bar.close) for bar in bars]
    assert card_board._home("SGLN") == "LSE"
    with pytest.raises(card_board.Waits, match="ISF with its dividends in"):
        card_board._bars(door, "ISF", True)

    with store.writing(history_bars.database(tmp_path)) as opened:  # a price judged untrue
        opened.daily(london["SGLN"], [], withdrawn=[days[5]])
    assert grind.main(["0"], {"KESTREL2_DATA": str(tmp_path)}) == 0
    fresh = history_bars.Daily(history_bars.database(tmp_path), sealed=True)
    assert days[5] not in [bar.day for bar in card_board._bars(fresh, "SGLN", True)]
