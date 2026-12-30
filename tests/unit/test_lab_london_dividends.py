"""The search job keeps a paying London fund with its dividends in (RB-1219)."""

from dataclasses import replace
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import archive, venues
from desk import bars as store
from desk.lines import TAG, Line
from desk.store import Bar
from lab import grid_queue, grind, history_bars, universe


def test_the_search_job_keeps_a_paying_london_fund_with_its_dividends_in(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    listed = {ln.symbol: ln for ln in universe.UNIVERSE if ln.venue == "LSE"}
    good, bad = listed["VUSA"], listed["ISF"]
    end = history_bars.SEALED_TO - timedelta(30)
    days = venues.sessions("LSE", end - timedelta(20), end)[-5:]

    def bars(*prices: str) -> list[Bar]:  # as many days as prices, from the first
        return [
            Bar(day, Decimal(p), Decimal(p), Decimal(p), Decimal(p), 1000)
            for day, p in zip(days, prices, strict=False)
        ]

    traded = bars("80", "80.1", "79.95", "79.95", "79.95")  # the broker's, a little off day two
    plain = bars("80", "80", "79.95", "79.95")  # five pence paid on day three; ends a day early
    adjusted = bars("79.95", "79.95", "79.95", "79.95")
    with store.writing(history_bars.database(tmp_path), store.Source.IBKR) as opened:
        opened.days(good, traded)
        opened.days(bad, plain)
    asked: list[str] = []

    def ask(line: Line, *_: object, **__: object) -> tuple[Bar, ...]:
        symbol = line.symbol.removesuffix(TAG)
        asked.append(symbol)
        if symbol == good.symbol:
            return tuple(adjusted if line.adjusted else plain)
        return tuple(bars("0.8", "0.8", "79.95", "79.95") if line.adjusted else plain)

    monkeypatch.setattr(archive, "fetch", ask)
    monkeypatch.setattr(grind, "walk", lambda *_, **__: "walked")
    monkeypatch.setattr(grid_queue, "main", lambda *_: 0)

    for _ in range(2):  # the second call of the day asks nothing, and still says what failed
        assert grind.main(["0"], {"KESTREL2_DATA": str(tmp_path)}) == 0
        assert f"{bad.symbol}: no dividends kept" in capsys.readouterr().out
    assert sorted(asked) == [bad.symbol] * 2 + [good.symbol] * 2  # funds not held: not asked

    def twin(line: Line) -> list[Bar]:
        named = replace(line, symbol=line.symbol + TAG, adjusted=True)
        try:
            return list(store.daily(history_bars.database(tmp_path), named))
        except LookupError:
            return []

    kept = twin(good)
    assert len(kept) == 4, "kept to the archive's last day, no further"
    paid = (kept[2].close - kept[1].close) - (traded[2].close - traded[1].close)
    assert abs(paid - Decimal("0.05")) < Decimal("0.001"), paid
    assert twin(bad) == []
