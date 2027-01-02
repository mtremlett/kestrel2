"""RB-1176: the pot's expected range is written before the sixty paper days, never after."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

from desk import day, streak
from desk.command import CAPITAL
from lab import feasibility, judge_pot


def test_the_range_is_written_before_the_sixty_days_and_never_after(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    run = [streak.Streak(10, None)]
    monkeypatch.setattr(streak, "count", lambda _records: run[0])
    today = datetime.now(UTC).date()

    def write(data: Path, low: str, high: str) -> int:
        return feasibility.main({"KESTREL2_DATA": str(data)}, ["range", low, high])

    late = tmp_path / "late"
    for data in (tmp_path, late):
        judge_pot.freeze(data, ["one"], today)
    kept = tmp_path / "judge" / "pot_range.json"
    assert write(tmp_path, "180", "-20") != 0 and not kept.exists(), "the ends are swapped"
    assert write(tmp_path, "-20", "NaN") != 0 and not kept.exists(), "not a number"
    assert write(tmp_path, "-20", "180") == 0, capsys.readouterr().err
    said = json.loads(kept.read_text(encoding="utf-8"))
    assert date.fromisoformat(said["written"]) == today
    assert write(tmp_path, "-50", "300") != 0, "a range is written once"
    assert json.loads(kept.read_text(encoding="utf-8")) == said
    fourth = feasibility.gate_now(tmp_path, today).criteria[3]
    assert not fourth.met and "cost" in fourth.why
    assert "-20" in fourth.why and "180" in fourth.why and str(today) in fourth.why
    run[0] = streak.Streak(11, None, 1, 1)
    assert write(late, "-20", "180") != 0, "the sixty days have begun"
    assert not (late / "judge" / "pot_range.json").exists()

    # the sixty met: the list's own gain, in per cent, and the cost of the fills decide it
    run[0] = streak.Streak(70, None, 2, 2, True)
    costs = tmp_path / "desk" / "fill_costs_pot.json"
    costs.parent.mkdir()
    days = [SimpleNamespace(day=today + timedelta(n)) for n in range(3)]
    monkeypatch.setattr(day, "records", lambda _root: days)
    for sold, verdict, met in (
        (250, "within", True),
        (250, "over", False),
        (300, "within", False),  # a gain of about 200 per cent, over the high
        (50, "within", False),  # a loss of about 50 per cent, under the low
    ):
        rows = ["execution_id,order_id,symbol,quantity,price,day"]
        for n, (way, price) in enumerate(((1, 100), (-1, sold))):
            order = f"{today:%Y%m%d}-one-VUAG,VUAG,{way * int(CAPITAL / 100)},{price}"
            rows.append(f"{n},{order},{days[1].day}")
        (tmp_path / "desk" / "ledger.csv").write_text("\n".join(rows) + "\n", "utf-8")
        fills = {"verdict": verdict, "through": str(today + timedelta(2))}
        costs.write_text(json.dumps(fills), encoding="utf-8")
        told = feasibility.gate_now(tmp_path, today).criteria[3]
        assert told.met is met, told.why
