"""A day's weather says which values it lacks and keeps the last known beside them (RB-753)."""

import json
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars, collector, keeper, weather
from desk.history_write import keeper as planted
from desk.lines import LINES
from desk.store import Bar


def test_weather_says_how_many_values_are_blank_and_keeps_the_last_known_with_its_day(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A figure FRED publishes a day late is not yet known at its day's close: the day's own value
    stays blank, the newest known one is written beside it under its own day, and the nightly
    roll's words count the blanks."""
    days = [date(2025, 1, 6) + timedelta(n + 2 * (n // 5)) for n in range(70)]  # weekdays only
    last, before = days[-1], days[-2]

    def fred(address: str) -> bytes:
        day = last if "series_id=T10Y2Y" in address else before
        return json.dumps({"observations": [{"date": day.isoformat(), "value": "4.1"}]}).encode()

    stamp = datetime(last.year, last.month, last.day, 22, 15, tzinfo=UTC)
    assert collector.run(tmp_path, {"FRED_API_KEY": "k"}, stamp, fred) == 0
    spy = next(line for line in LINES if line.symbol == "SPY")
    closes = [Decimal(100 + n % 9) for n in range(len(days))]
    planted(tmp_path / bars.LIVE, {"SPY": 1})(
        spy, "1d", tuple(Bar(d, c, c, c, c, 1) for d, c in zip(days, closes, strict=True))
    )
    assert keeper.main(tmp_path, stamp + timedelta(minutes=30), ["--roll"]) == 0
    text = (tmp_path / weather.FOLDER / "market.jsonl").read_text("utf-8")
    row = json.loads(text.splitlines()[-1])
    assert (row["day"], row["T10Y2Y"], row["VIXCLS"]) == (last.isoformat(), "4.1", "")
    kept = row.get("VIXCLS_known"), row.get("VIXCLS_day")
    assert kept == ("4.1", before.isoformat()), f"the last known VIX is not kept: {kept}"
    said = capsys.readouterr().out
    assert f"3 of 4 values of {last} blank" in said, f"the blanks are not said: {said}"
