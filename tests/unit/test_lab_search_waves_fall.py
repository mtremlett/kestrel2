"""A wave's report gives the worst fall and the trades beside each return it names (RB-1114)."""

import json
from pathlib import Path

import pytest

from lab import search_waves
from lab.presets import STOP_BLOCKS

EMA = "price_vs_ema_vs_time"


def test_a_waves_report_tells_the_worst_fall_and_trades_beside_each_return(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = tmp_path / "grind"
    folder.mkdir()
    first, second = [each.value for each in STOP_BLOCKS][:2]
    shut, still = [1, 2, "100", "101"], [9, None, "100", None]
    for name, fall, closed in (("LSE-AAA", 0.3, 3), ("LSE-BBB", 0.1, 1)):
        trades = [shut] * closed + [still]
        rows = [
            [[21], first, trades, 0.5, 0.2, fall, 1.0, ""],
            [[21], second, [shut] * 7, 0.2, 0.1, 0.9, 1.0, ""],  # not the one named
        ]
        text = json.dumps(f"{EMA} planted") + "\n" + json.dumps(rows) + "\n"
        (folder / f"{EMA}-{name}.jsonl").write_text(text, encoding="utf-8")

    assert search_waves.main([EMA], {"KESTREL2_DATA": str(tmp_path)}) == 0

    said = capsys.readouterr().out.splitlines()
    told = {
        "all tickers:": "worst fall 20.0% and 2 closed trades in the middle",
        "LSE-AAA on its own:": "worst fall 30.0%, 3 closed trades",
        "LSE-BBB on its own:": "worst fall 10.0%, 1 closed trades",
    }
    for who, figures in told.items():
        assert any(who in line and figures in line for line in said), (who, said)
