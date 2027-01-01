"""A wave's report knows holding on his held lines too (RB-1206)."""

import json
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars as store
from desk import venues
from desk.store import Bar
from lab import history_bars, search_waves, universe
from lab.grid_search import LEG
from lab.presets import STOP_BLOCKS
from lab.worlds import YEAR

EMA = "price_vs_ema_vs_time"


def test_a_waves_report_says_what_holding_made_on_a_held_line_off_the_research_list(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Holding is first open to last close, both legs off, and the line is counted."""
    research = {(line.symbol, line.venue) for line in universe.UNIVERSE}
    held, unheld = [
        line
        for line in universe.WATCHLIST
        if line.venue == "LSE" and (line.symbol, line.venue) not in research
    ][:2]
    days = venues.sessions("LSE", history_bars.SEALED_TO - timedelta(200), history_bars.SEALED_TO)
    closes = [Decimal(100 + i) / 2 for i in range(len(days))]
    bars = [Bar(day, c, c, c, c, 1000) for day, c in zip(days, closes, strict=True)]
    (tmp_path / "grind").mkdir()
    with store.writing(history_bars.database(tmp_path), store.Source.ARCHIVE) as opened:
        opened.days(held, bars)
    stop, declared = next(iter(STOP_BLOCKS)).value, search_waves.settings(EMA)
    rows = [[list(declared[at]), stop, [], 0.0, 50.0, 0.1, 1.0, ""] for at in (6, 7, 8)]
    text = json.dumps("planted") + "\n" + json.dumps(rows) + "\n"
    for line in (held, unheld):
        (tmp_path / "grind" / f"{EMA}-LSE-{line.symbol}.jsonl").write_text(text, "utf-8")
    grown = float(closes[-1] / closes[0]) * (1 - LEG) ** 2
    holding = f"holding the line {grown ** (YEAR / len(days)) - 1:.1%} a year"

    assert search_waves.main([EMA], {"KESTREL2_DATA": str(tmp_path)}) == 0

    said = capsys.readouterr().out.splitlines()
    for line, words in ((held, holding), (unheld, "holding the line not known")):
        own = next(text for text in said if f"LSE-{line.symbol} on its own:" in text)
        assert words in own, said
    pooled = next(text for text in said if "all tickers:" in text)
    assert "beat holding on 1 of 1, not known on 1" in pooled, said
