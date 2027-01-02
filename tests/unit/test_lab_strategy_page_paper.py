"""RB-1276: the page of strategies tells each one's paper result, its weather and today's."""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal
from pathlib import Path

from desk import book
from desk.book_fills import round_trips
from desk.broker import Fill
from desk.command import ROOT
from desk.lines import TRADED
from desk.strategy import STRATEGIES
from lab import judge_results, judge_top, strategy_page

BOUGHT, SOLD = date(2026, 12, 29), date(2026, 12, 30)
UNRATED = date(2026, 12, 31)  #: no exchange rate is kept for this day


def _fill(name: str, symbol: str, shares: int, price: str, day: date) -> Fill:
    said = name.replace("-", " ")
    return Fill(
        f"{symbol}{shares}.01", f"{day:%Y%m%d}-{said}-{symbol}", symbol, shares, Decimal(price), day
    )


def _page(data: Path) -> tuple[str, dict[str, str]]:
    """The words above the strategies, and each strategy's own entry."""
    assert strategy_page.main({"KESTREL2_DATA": str(data)}) == 0
    text = (data / strategy_page.PAGE).read_text(encoding="utf-8")
    entries = {one[2:].split(": ")[0]: one for one in text.splitlines() if one.startswith("- ")}
    return text.split("\n- ")[0], entries


def test_the_page_tells_each_strategys_paper_result_its_weather_and_the_weather_now(
    tmp_path: Path,
) -> None:
    """One closed a trade, one holds, one sold on a day with no rate, the rest never traded."""
    closed, holding, owed, idle = sorted(STRATEGIES)[:4]
    root = tmp_path / ROOT
    root.mkdir()
    for day in (BOUGHT, SOLD):
        book.record_rates(root, day, {"GBP": Decimal(1)})
    fills = (
        _fill(closed, "VUAG", 10, "100", BOUGHT),
        _fill(holding, "EQQQ", 2, "400", BOUGHT),
        _fill(closed, "VUAG", -10, "110", SOLD),
        _fill(owed, "ISF", 5, "9", BOUGHT),
        _fill(owed, "ISF", -5, "10", UNRATED),
    )
    book._record(root, fills)
    (trip,) = round_trips(root, TRADED, strict=False)
    assert 0 < trip.profit < 100, "the made-up trade is not the one meant"
    kinds = {kind: list[str]() for kind in judge_top.WEATHERS}
    now, other = judge_top.WEATHERS[:2]
    kinds[other] = [closed]
    ranking = tmp_path / judge_top.TOP_KEPT
    ranking.parent.mkdir(parents=True, exist_ok=True)
    ranking.write_text(json.dumps({"day": "2026-12-31", "weather": now, "in": kinds}) + "\n")
    assert judge_results.newest(tmp_path) == {}, "no answer of the ladder is needed for this"

    head, said = _page(tmp_path)

    assert f"weather at the close of 2026-12-31: {now}" in head.lower(), head
    assert f"1 paper trade closed, {trip.profit:+,.2f} pounds after costs" in said[closed]
    assert "still holds" not in said[closed]
    assert f"best five in: {other}" in said[closed]
    assert "0 paper trades closed" in said[holding] and "still holds EQQQ" in said[holding]
    assert "best five in: none" in said[holding]
    assert "0 paper trades closed" in said[owed] and "still holds" not in said[owed]
    assert "left out: no exchange rate kept for 2026-12-31" in said[owed]
    assert "left out" not in said[closed] + said[holding]
    assert "never traded on paper" in said[idle]

    ranking.unlink()
    head, said = _page(tmp_path)
    assert "weather: not known" in head.lower(), head
    assert "best five in: not known" in said[closed]
