"""The weather the desk records each day (desk/weather.py)."""

from __future__ import annotations

import json
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars, weather
from desk.history_write import keeper
from desk.lines import LINES
from desk.store import Bar


def _bars(closes: list[int]) -> list[Bar]:
    start = date(2024, 1, 1)
    return [
        Bar(start + timedelta(n), Decimal(c), Decimal(c), Decimal(c), Decimal(c), 1)
        for n, c in enumerate(closes)
    ]


CLOSES = [100 + (n * 7) % 11 for n in range(40)]


def test_realised_volatility_is_recorded_each_day_before_it_acts(tmp_path: Path) -> None:
    bars = _bars(CLOSES)
    readings = weather.realised_volatility(bars)
    assert len(readings) == len(CLOSES) - weather.VOL_DAYS
    assert bars[weather.VOL_DAYS - 1].day not in readings  # too few returns: no guess
    assert weather.record(tmp_path, "VUSA", bars) == len(readings)
    assert weather.record(tmp_path, "VUSA", bars) == 0  # a second call adds nothing
    assert len((tmp_path / "VUSA.jsonl").read_text().splitlines()) == len(readings)


def test_a_reading_never_reads_a_later_bar() -> None:
    whole = weather.realised_volatility(_bars(CLOSES))
    cut = weather.realised_volatility(_bars(CLOSES[:30]))
    assert cut and all(whole[day] == vol for day, vol in cut.items())


def test_bars_out_of_order_are_refused() -> None:
    bars = _bars(CLOSES)
    with pytest.raises(ValueError, match="oldest first"):
        weather.realised_volatility(bars[::-1])


def test_index_trend_and_breadth_are_recorded_each_day_from_the_desks_bars(tmp_path: Path) -> None:
    up = _bars([100 + n for n in range(80)])
    down = _bars([200 - n for n in range(80)])
    lines = {"INDEX": up, "DOWN": down}
    shares = weather.breadth(lines)
    assert set(shares) == set(weather.above_trend(up))
    assert {s.share for s in shares.values()} == {Decimal("0.5")}
    assert all(weather.above_trend(up).values()) and not any(weather.above_trend(down).values())
    assert weather.record_market(tmp_path, "INDEX", lines) == len(shares)
    assert weather.record_market(tmp_path, "INDEX", lines) == 0
    cut = weather.above_trend(up[:60])
    assert cut and all(weather.above_trend(up)[day] == above for day, above in cut.items())
    with pytest.raises(ValueError, match="oldest first"):
        weather.above_trend(up[::-1])


def test_the_weather_command_records_each_lines_day_once_however_often_run(tmp_path: Path) -> None:
    keep = keeper(tmp_path / bars.LIVE, {"SPY": 1, "VUAG": 1})
    days = [date(2025, 1, 6) + timedelta(n + 2 * (n // 5)) for n in range(70)]  # weekdays only
    for symbol in ("SPY", "VUAG"):
        line = next(line for line in LINES if line.symbol == symbol)
        closes = [Decimal(100 + n % 9) for n in range(len(days))]
        keep(line, "1d", tuple(Bar(d, c, c, c, c, 1) for d, c in zip(days, closes, strict=True)))
    assert weather.main(tmp_path) == 0
    folder = tmp_path / weather.FOLDER
    first = {p.name: p.read_text() for p in folder.iterdir()}
    assert set(first) == {"SPY.jsonl", "VUAG.jsonl", "market.jsonl"}
    assert len(first["SPY.jsonl"].splitlines()) == len(days) - weather.VOL_DAYS
    assert len(first["market.jsonl"].splitlines()) == len(days) - weather.TREND_DAYS + 1
    assert weather.main(tmp_path) == 0
    assert {p.name: p.read_text() for p in folder.iterdir()} == first


def test_each_days_breadth_names_how_many_of_the_lines_given_it_was_read_on(tmp_path: Path) -> None:
    late = _bars([200 - n for n in range(80)])[30:]  # its first trend reading is the last day
    lines = {"INDEX": _bars([100 + n for n in range(80)]), "LATE": late}
    shares = weather.breadth(lines)
    assert shares[min(shares)] == (Decimal(1), 1) and shares[late[-1].day] == (Decimal("0.5"), 2)
    weather.record_market(tmp_path, "INDEX", lines)
    rows = [json.loads(row) for row in (tmp_path / "market.jsonl").read_text().splitlines()]
    assert [(rows[n]["read"], rows[n]["of"], rows[n]["breadth"]) for n in (0, -1)] == [
        ("1", "2", "1.0000"),
        ("2", "2", "0.5000"),
    ]
