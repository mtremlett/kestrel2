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
