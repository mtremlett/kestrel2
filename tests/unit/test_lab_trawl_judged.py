"""Each winner of the wide search judged by the new ladder from its own kept trades and its
line's stored prices, and a winner that cannot be read named, never stopping the rest."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from desk import bars as database
from desk import venues
from desk.bars import Source
from desk.lines import Line
from desk.store import Bar
from lab import batch, cell, judge_final, judge_tries, sweep, trawl_board, trawl_judged, universe

DAY = date(2026, 11, 13)
START = DAY - timedelta(3 * 365)
RULE, ROW, TRIES = "breakout_20_10", "breakout", 5_000


def _winner(line: Line) -> trawl_board.Winner:
    on = f"{line.symbol}.{line.venue}"
    return trawl_board.Winner(on, ROW, RULE, ("20", "10"), 1, TRIES, 0.99, 1.2, None, None)


def test_each_trawl_winner_is_judged_from_its_own_kept_trades_and_one_unread_is_named(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    held, absent = universe.UNIVERSE[0], universe.UNIVERSE[1]
    days = venues.sessions(held.venue, START, DAY)
    wave = [Decimal(100 + 3 * (n % 40 if n % 80 < 40 else 40 - n % 40)) for n in range(len(days))]
    bars = [Bar(d, p, p + 1, p - 1, p, 9) for d, p in zip(days, wave, strict=True)]
    with database.writing(tmp_path / database.LIVE, Source.ARCHIVE) as opened:
        opened.daily(held, bars)
    journals = tmp_path / "kept" / "quick"
    journal = sweep.journal(journals, held)
    journal.parent.mkdir(parents=True)
    kept = batch.run([cell.Cell(RULE, held, START, DAY)], {held: bars}.__getitem__, journal)
    trades = [t for r in kept if isinstance(r, cell.Record) for t in r.trades]
    assert trades, "the planted wave must give the winner real trades"
    trawl_board.write(tmp_path / "trawl-winners.json", [_winner(held), _winner(absent)])
    handed: list[Any] = []
    answer = judge_final.answer

    def spy(strategy: Any, *rest: Any) -> Any:
        handed.append(strategy)
        return answer(strategy, *rest)

    monkeypatch.setattr(judge_final, "answer", spy)
    got = trawl_judged.judged(tmp_path, journals)
    on = f"{held.symbol}.{held.venue}"
    assert [(j.line, j.row, j.mark) for j in got.judged] == [(on, ROW, judge_tries.mark(TRIES))]
    assert got.judged[0].final.verdict in judge_final.Verdict
    (book,) = handed
    assert len(book.closes) == len(bars), "its book is its line's stored days, never planted"
    assert int((book.weights != 0).sum()) > 0, "its book holds on the days of its own trades"
    missing = f"{absent.symbol}.{absent.venue}/{ROW}"
    assert list(got.unread) == [missing] and absent.symbol in got.unread[missing]
