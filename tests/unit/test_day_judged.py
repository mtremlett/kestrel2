"""day: the trading day hands back what it judged beside its orders (money-day-hands-back)."""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal
from pathlib import Path

from test_day import ARCHIVE, DAYS, FIVE

from desk import day, strategy
from desk.broker import Pretend


def test_a_day_hands_back_the_pairs_it_decided_and_each_line_dropped_with_its_reason(
    tmp_path: Path,
) -> None:
    """Four lines, one with no rate in pounds, one with no tradeable price: the other two's
    strategy pairs are counted, the two dropped are named with why, a killed rule is named
    barred, and nothing here changes its orders."""
    lines = {line.symbol: line for line in ARCHIVE}
    usd = replace(lines["C"], currency="USD")
    keep = {"A", "B", "D"}
    before = {
        (usd if line.symbol == "C" else line): tuple(b for b in bars if b.day < DAYS[21])
        for line, bars in ARCHIVE.items()
        if line.symbol in keep | {"C"}
    }
    broker = Pretend(ARCHIVE, {})
    broker.open(DAYS[21])
    rates, live = {"GBP": Decimal(1)}, {"D": Decimal(0)}
    kill = frozenset({"bollinger_pullback"})
    got: list[day.Judged] = []
    day.trade(tmp_path, before, broker, FIVE, DAYS[21], rates, live=live, killed=kill, judged=got)
    (judged,) = got
    assert judged.due == 4 and judged.pairs == 2 * len(strategy.STRATEGIES)
    assert {f.symbol: f.why for f in judged.dropped}.keys() == {"C", "D"}
    reasons = {f.symbol: f.why for f in judged.dropped}
    assert "no rate in pounds for USD" in reasons["C"] and "not tradeable" in reasons["D"]
    assert judged.barred == ("bollinger_pullback",)
