"""A search ended in the middle of a write carries on from the last whole line."""

from pathlib import Path

import pytest
from test_strategy import _walk

from desk.spans import DAILY
from lab import grid_judge, grid_search, grind, search_waves, universe


def test_a_file_cut_in_its_last_line_is_judged_and_carried_on_as_if_never_cut(
    tmp_path: Path,
) -> None:
    bars = _walk(3, 800)
    settings = search_waves.settings("ema_cross")[:3]
    whole = grid_search.search("ema_cross", bars, settings, tmp_path / "whole")
    cut = tmp_path / "ema_cross-cut"
    cut.write_bytes((tmp_path / "whole").read_bytes().rstrip()[:-20])
    tries, _ = grid_judge.judge(cut, universe.UNIVERSE[0], bars, DAILY)
    assert tries == len(whole.rows) * 2 // 3
    cut.rename(tmp_path / "ema_cross-cut.jsonl")
    assert grind.tries(tmp_path) == tries
    (tmp_path / "ema_cross-cut.jsonl").rename(cut)
    again = grid_search.search("ema_cross", bars, settings, cut)
    assert again.rows == whole.rows
    assert grid_search.search("ema_cross", bars, settings, cut).rows == whole.rows
    cut.write_bytes((tmp_path / "whole").read_bytes()[:20])  # cut inside its first line
    with pytest.raises(ValueError, match="not judged"):
        grid_judge.judge(cut, universe.UNIVERSE[0], bars, DAILY)
    grind._set_aside(cut, "ema_cross", bars)  # nothing whole to set aside
    assert grid_search.search("ema_cross", bars, settings, cut).rows == whole.rows
    cut.write_text("another search", encoding="utf-8")
    with pytest.raises(ValueError, match="carry on refused"):
        grid_search.search("ema_cross", bars, settings, cut)
    assert cut.read_text(encoding="utf-8") == "another search"
