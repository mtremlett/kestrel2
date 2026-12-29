"""A wave's report never names a lone lucky setting (RB-1114)."""

import json
from pathlib import Path

import pytest

from lab import search_waves
from lab.presets import STOP_BLOCKS

EMA = "price_vs_ema_vs_time"


def test_a_waves_report_names_the_setting_whose_neighbours_earned_too(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = tmp_path / "grind"
    folder.mkdir()
    stop = next(iter(STOP_BLOCKS)).value
    declared = search_waves.settings(EMA)
    # a lone high one between two losers, a run of three, and a higher one with no neighbour
    yearly = {1: -0.1, 2: 0.9, 3: -0.1, 6: 0.2, 7: 0.3, 8: 0.2, 12: 1.5}
    rows = [[list(declared[at]), stop, [], 0.0, got, 0.1, 1.0, ""] for at, got in yearly.items()]
    for name in ("LSE-AAA", "LSE-BBB"):
        text = json.dumps(f"{EMA} planted") + "\n" + json.dumps(rows) + "\n"
        (folder / f"{EMA}-{name}.jsonl").write_text(text, encoding="utf-8")

    assert search_waves.main([EMA], {"KESTREL2_DATA": str(tmp_path)}) == 0

    said = capsys.readouterr().out.splitlines()
    for who in ("all tickers:", "LSE-AAA on its own:", "LSE-BBB on its own:"):
        named = f"{who} {declared[7]} stop {stop}: 30.0% a year"
        assert any(named in line for line in said), (who, said)
