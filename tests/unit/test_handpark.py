"""handpark: his hand-kept file of parked lines is read once at its boundary; a blank line is no
row, and a row not of three fields is refused naming the file and the row (R-RUNNER-397)."""

from __future__ import annotations

from pathlib import Path

import pytest

from desk import handpark


def test_a_blank_line_in_the_parked_file_is_no_row_and_a_short_row_is_named(
    tmp_path: Path,
) -> None:
    """A trailing blank line parks nothing and stops nothing; a short row names itself."""
    kept = tmp_path / handpark.FILE
    kept.write_text("symbol,who,why\r\nVOD,him,earnings\r\n\r\n", encoding="utf-8")
    assert handpark.parked(tmp_path) == {"VOD": "him: earnings"}, "the blank line is no row"
    kept.write_text("symbol,who,why\r\nVOD,him\r\n", encoding="utf-8")
    with pytest.raises(ValueError, match=r"parked\.csv.*\['VOD', 'him'\]"):
        handpark.parked(tmp_path)


def test_a_parked_file_saved_with_a_byte_order_mark_parks_its_symbol(tmp_path: Path) -> None:
    """Excel's CSV UTF-8 and Notepad put a mark before the head: the file is read, not refused."""
    (tmp_path / handpark.FILE).write_bytes(b"\xef\xbb\xbfsymbol,who,why\r\nVOD,him,earnings\r\n")
    assert handpark.parked(tmp_path) == {"VOD": "him: earnings"}


def test_a_line_parked_by_two_hands_stays_parked_until_each_releases_it(tmp_path: Path) -> None:
    """Each parker keeps its own row (EMG-01): the watch's release leaves his park standing."""
    handpark.park(tmp_path, "VOD", "watch", "fell 30%")
    handpark.park(tmp_path, "VOD", "him", "earnings")
    handpark.park(tmp_path, "VOD", "him", "again")  #: one row per parker: his first stands
    assert handpark.parked(tmp_path) == {"VOD": "watch: fell 30%; him: earnings"}
    handpark.release(tmp_path, "watch", {"VOD"})
    assert handpark.parked(tmp_path) == {"VOD": "him: earnings"}, "his park outlives the watch's"
    handpark.release(tmp_path, "him", {"VOD"})
    assert handpark.parked(tmp_path) == {}
