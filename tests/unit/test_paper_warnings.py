"""IBKR's own warnings are read past; an unknown code still stops (root-blocker row 796)."""

import pytest

from desk import paper


def test_ibkr_warnings_are_read_past_and_an_unknown_code_still_stops() -> None:
    """2100 and 2109 are notices, read past; 9999 and 2170 are unknown and refused as faults."""
    for code in ("2100", "2109", "2169"):
        fields = [paper.NEWS, "2", "-1", code, "Warning: a notice, no fault"]
        assert paper.other(fields) == paper.NEWS
    for code in ("9999", "2170", "2099"):
        with pytest.raises(ConnectionError, match=code):
            paper.other([paper.NEWS, "2", "-1", code, "something new"])
