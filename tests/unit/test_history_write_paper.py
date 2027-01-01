"""The command that proves which lines the broker gives a price for, toward the paper list."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from desk import bars, history, history_write, listing
from desk.lines import LINES
from desk.store import Bar, Refused


def test_each_side_of_the_paper_list_names_its_proven_lines_its_refusals_and_how_short_it_is(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """RB-1128: a line counts toward the fifty of its side only once the broker gave a price."""
    london = [line for line in LINES if line.venue == "LSE"][:2]
    us = [line for line in LINES if line.venue == "US"][:3]
    good_london, unlisted, good_us, refused, silent = *london, *us
    price = Decimal(10)
    bar = Bar(date(2026, 11, 16), price, price + 1, price - 1, price, 1000)
    listed: dict[str, listing.Listing | listing.Unlisted] = {
        x.symbol: listing.Listing(x, "1", "SMART", 1, ((Decimal(0), Decimal("0.01")),))
        for x in (good_london, *us)
    }
    listed[unlisted.symbol] = listing.Unlisted(unlisted, "the broker lists none")

    def page(line: Any, frame: str, *_: Any) -> Any:
        assert history.DEEP_REACH[frame]  # the real page asks back this far
        if line == silent:
            raise TimeoutError("no answer")
        return Refused("no market data") if line == refused else (bar,)

    monkeypatch.setattr("desk.history_write.POLLED_LINES", (*london, *us))
    monkeypatch.setattr(history, "quiet", lambda _: True)
    monkeypatch.setattr(listing, "kept", lambda *_: listed)
    monkeypatch.setattr(history, "page", page)
    now = datetime(2026, 11, 17, 20, tzinfo=UTC)

    assert history_write.main(tmp_path, now, ["paper"]) == 0

    said = capsys.readouterr().out
    assert f"LSE: 1 of 50 proven, 49 short: {good_london.symbol}\n" in said, said
    assert f"US: 1 of 50 proven, 49 short: {good_us.symbol}\n" in said, said
    assert f"{unlisted.symbol}: the broker lists none" in said, said
    assert f"{refused.symbol}: no market data" in said, said
    assert f"{silent.symbol}: unheard, no answer" in said, said
    for line in (good_london, good_us):
        held = bars.sources(tmp_path / bars.LIVE, line, bars.DAILY)
        assert held.get(bars.Source.IBKR), line.symbol
