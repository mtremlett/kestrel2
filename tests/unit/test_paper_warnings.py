"""IBKR's own warnings are read past; an unknown code still stops (root-blocker row 796)."""

import pytest

from desk import paper


def test_the_published_warning_run_lives_in_the_doors_one_table() -> None:
    """Every code 2100-2169 has one kind in ANSWERS; 2099 and 2170 have none."""
    for n in range(2100, 2170):
        assert isinstance(paper.ANSWERS.get(str(n)), paper.Kind), n
    assert "2099" not in paper.ANSWERS and "2170" not in paper.ANSWERS


def test_ibkr_warnings_are_read_past_and_an_unknown_code_still_stops() -> None:
    """2100 and 2109 are notices, read past; 9999 and 2170 are unknown and refused as faults."""
    for code in ("2100", "2109", "2169"):
        fields = [paper.NEWS, "2", "-1", code, "Warning: a notice, no fault"]
        assert paper.other(fields) == paper.NEWS
    for code in ("9999", "2170", "2099"):
        with pytest.raises(ConnectionError, match=code):
            paper.other([paper.NEWS, "2", "-1", code, "something new"])
