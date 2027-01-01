"""A search stopped in the middle of writing a result carries on."""

from pathlib import Path

from test_strategy import _walk

from lab import grid_search

SETTINGS = ((5, 21), (9, 21), (12, 50))


def test_a_result_cut_short_by_a_stop_is_tried_again_and_the_file_reads_whole(
    tmp_path: Path,
) -> None:
    bars = _walk(3, 800)
    whole = grid_search.search("ema_cross", bars, SETTINGS, tmp_path / "whole")
    file = tmp_path / "cut"
    grid_search.search("ema_cross", bars, SETTINGS, file)
    file.write_bytes(file.read_bytes()[:-40])

    carried = grid_search.search("ema_cross", bars, SETTINGS, file)
    assert (carried.tried, list(carried.rows)) == (whole.tried, list(whole.rows))
    again = grid_search.search("ema_cross", bars, SETTINGS, file)
    assert list(again.rows) == list(whole.rows)
