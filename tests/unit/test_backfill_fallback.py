"""A day the free archive fills after the broker refused it keeps the broker's words (RB-1181)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

from desk import backfill, bars, fallbacks
from desk.bars import Source
from desk.lines import LINES, Line
from desk.store import Bar, Refused

ISF = next(line for line in LINES if line.symbol == "ISF")
LOST = date(2025, 10, 24)
TODAY = date(2026, 11, 17)
WORDS = "the broker's 200: no data"


def bar(day: date, close: str) -> Bar:
    price = Decimal(close)
    return Bar(day, price, price + 1, price - 1, price, 1000)


def test_a_day_the_archive_gives_after_a_broker_refusal_keeps_the_brokers_words(
    tmp_path: Path,
) -> None:
    path = tmp_path / bars.LIVE
    with bars.writing(path) as held:
        held.days(ISF, [bar(date(2025, 10, 23), "10")])

    def broker(_line: Line, day: date) -> list[Bar] | Refused:
        return Refused(WORDS)

    def archived(_line: Line, day: date) -> list[Bar] | Refused:
        return [bar(LOST, "10")] if day == LOST else Refused("empty")

    wrote, named = backfill.fill(
        path, [(ISF, LOST)], backfill.ordered(broker, archived), TODAY
    )
    assert wrote == [f"ISF {LOST}: archive, backfilled"] and not named
    assert bars.sources(path, ISF, bars.DAILY)[Source.BACKFILL] == 1

    kept = fallbacks.read(path)
    assert [
        (row["symbol"], row["day"], row["source"]) for row in kept
    ] == [(ISF.symbol, str(LOST), Source.BACKFILL.value)]
    assert any(WORDS in why for why in kept[0]["why"])
