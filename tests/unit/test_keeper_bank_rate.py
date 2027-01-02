"""The Bank Rate, read from the kept sterling overnight rate by the night's roll (RB-1275)."""

import json
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars, collector, keeper
from desk.command import ROOT
from desk.day_told import BANK_RATE, bank_rates
from desk.history_write import keeper as planted
from desk.lines import LINES
from desk.store import Bar


def test_the_nights_roll_writes_each_change_of_bank_rate_from_the_kept_overnight_rate(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    desk = tmp_path / ROOT  # where the day reads it, not the data folder above
    desk.mkdir()
    stamp = datetime(2026, 2, 9, 22, 15, tzinfo=UTC)
    spy = next(line for line in LINES if line.symbol == "SPY")
    flat = Decimal(100)
    bar = Bar(date(2026, 2, 6), flat, flat, flat, flat, 1)
    planted(tmp_path / bars.LIVE, {"SPY": 1})(spy, "1d", (bar,))

    def collected(sonia: dict[str, str]) -> None:
        def fred(address: str) -> bytes:
            told = sonia if "series_id=IUDSOIA" in address else {"2026-02-06": "4.1"}
            rows = [{"date": day, "value": value} for day, value in told.items()]
            return json.dumps({"observations": rows}).encode()

        assert collector.run(tmp_path, {"FRED_API_KEY": "k"}, stamp, fred) == 0
        capsys.readouterr()

    assert keeper.main(tmp_path, stamp, ["--roll"]) == 0  # nothing held: said, no miss
    assert "no overnight rate is held" in capsys.readouterr().out
    sonia = {"2025-12-31": "3.97", "2026-01-05": "3.73", "2026-02-04": "3.72"}
    collected(sonia | {"2026-02-05": "3.47", "2026-02-06": "3.48"})
    wanted = [(date(2026, 1, 5), Decimal("0.0375")), (date(2026, 2, 5), Decimal("0.035"))]
    for _ in range(2):
        assert keeper.main(tmp_path, stamp, ["--roll"]) == 0
        assert bank_rates(desk, date(2026, 2, 9)) == wanted
    kept = (desk / BANK_RATE).read_text("utf-8")
    assert len(kept.splitlines()) == 2
    collected({"2026-02-09": "3.36"})  # 0.11 from 3.25, the nearest quarter
    assert keeper.main(tmp_path, stamp, ["--roll"]) == 1
    assert "2026-02-09 is 3.36" in capsys.readouterr().err
    assert (desk / BANK_RATE).read_text("utf-8") == kept
