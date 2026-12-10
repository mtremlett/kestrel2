"""The weather the desk records each day (desk/weather.py)."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars, collector, weather
from desk.history_write import keeper
from desk.lines import LINES
from desk.store import Bar


def _bars(closes: list[int]) -> list[Bar]:
    start = date(2024, 1, 1)
    return [
        Bar(start + timedelta(n), Decimal(c), Decimal(c), Decimal(c), Decimal(c), 1)
        for n, c in enumerate(closes)
    ]


def _macro(root: Path) -> None:
    """Plant a store: fetched on 23 Feb 2024 (22:00) and 26 Feb (22:00, revising the 23rd)."""

    def fred(rows: list[dict[str, str]]) -> collector.Ask:
        return lambda _: json.dumps({"observations": rows}).encode()

    first = [{"date": "2024-02-22", "value": "."}, {"date": "2024-02-23", "value": "4.1"}]
    second = [{"date": "2024-02-23", "value": "4.2"}, {"date": "2024-02-26", "value": "4.3"}]
    env = {"FRED_API_KEY": "k"}
    with pytest.MonkeyPatch.context() as patch:  # the collector's own list lacks the 3-month VIX
        patch.setattr(collector, "SERIES", (*collector.SERIES, "VXVCLS"))
        assert collector.run(root, env, datetime(2024, 2, 23, 22, tzinfo=UTC), fred(first)) == 0
        assert collector.run(root, env, datetime(2024, 2, 26, 22, tzinfo=UTC), fred(second)) == 0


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
    _macro(tmp_path)
    up = _bars([100 + n for n in range(80)])
    down = _bars([200 - n for n in range(80)])
    lines = {"INDEX": up, "DOWN": down}
    shares = weather.breadth(lines)
    assert set(shares) == set(weather.above_trend(up))
    assert {s.share for s in shares.values()} == {Decimal("0.5")}
    assert all(weather.above_trend(up).values()) and not any(weather.above_trend(down).values())
    assert weather.record_market(tmp_path, tmp_path, "INDEX", lines) == len(shares)
    assert weather.record_market(tmp_path, tmp_path, "INDEX", lines) == 0
    cut = weather.above_trend(up[:60])
    assert cut and all(weather.above_trend(up)[day] == above for day, above in cut.items())
    with pytest.raises(ValueError, match="oldest first"):
        weather.above_trend(up[::-1])


def test_the_weather_command_records_each_lines_day_once_however_often_run(tmp_path: Path) -> None:
    _macro(tmp_path)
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
    _macro(tmp_path)
    late = _bars([200 - n for n in range(80)])[30:]  # its first trend reading is the last day
    lines = {"INDEX": _bars([100 + n for n in range(80)]), "LATE": late}
    shares = weather.breadth(lines)
    assert shares[min(shares)] == (Decimal(1), 1) and shares[late[-1].day] == (Decimal("0.5"), 2)
    weather.record_market(tmp_path, tmp_path, "INDEX", lines)
    rows = [json.loads(row) for row in (tmp_path / "market.jsonl").read_text().splitlines()]
    assert [(rows[n]["read"], rows[n]["of"], rows[n]["breadth"]) for n in (0, -1)] == [
        ("1", "2", "1.0000"),
        ("2", "2", "0.5000"),
    ]


def test_each_days_weather_records_the_yield_curve_credit_spread_and_vix_known_by_its_close(
    tmp_path: Path,
) -> None:
    _macro(tmp_path)
    lines = {"INDEX": _bars([100 + n for n in range(80)])}
    assert weather.record_market(tmp_path, tmp_path, "INDEX", lines) == 31
    rows = {
        row["day"]: row
        for row in map(json.loads, (tmp_path / "market.jsonl").read_text().splitlines())
    }
    for series in weather.MACRO:  # the 23rd's 4.2 came after its close; the 22nd had none
        assert [rows[d][series] for d in ("2024-02-22", "2024-02-23", "2024-02-26")] == [
            "",
            "4.1",
            "4.3",
        ]
        assert rows["2024-02-27"][series] == ""  # no value that day: blank, never carried
    assert weather.record_market(tmp_path, tmp_path, "INDEX", lines) == 0


def test_each_days_weather_records_the_three_month_vix_known_by_its_close(tmp_path: Path) -> None:
    _macro(tmp_path)
    lines = {"INDEX": _bars([100 + n for n in range(80)])}
    weather.record_market(tmp_path, tmp_path, "INDEX", lines)
    rows = [json.loads(row) for row in (tmp_path / "market.jsonl").read_text().splitlines()]
    by_day = {row["day"]: row for row in rows}
    assert [by_day[d]["VXVCLS"] for d in ("2024-02-22", "2024-02-23", "2024-02-26")] == [
        "",
        "4.1",
        "4.3",
    ]
    assert all(row["VXVCLS"] == "" for row in rows if row["day"] > "2024-02-26")


def test_each_days_advances_and_declines_are_recorded_beside_its_breadth(tmp_path: Path) -> None:
    _macro(tmp_path)
    flat = [100 + n for n in range(49)]  # fifty days: the index's first trend reading is the last
    lines = {
        "INDEX": _bars(flat + [150]),
        "UP": _bars(flat + [150]),
        "DOWN": _bars(flat + [10]),
        "SAME": _bars(flat + [flat[-1]]),
        "NEW": _bars(flat + [1])[49:],  # no previous close that day: in neither
    }
    assert weather.record_market(tmp_path, tmp_path, "INDEX", lines) == 1
    assert weather.record_market(tmp_path, tmp_path, "INDEX", lines) == 0
    (row,) = map(json.loads, (tmp_path / "market.jsonl").read_text().splitlines())
    assert (row["advances"], row["declines"]) == ("2", "1")
