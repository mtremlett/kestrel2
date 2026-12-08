"""The set's survivorship line (`lab/ladder_survivors.py`)."""

from __future__ import annotations

from desk.lines import Line
from lab.ladder_preflight import LEFT_OUT
from lab.ladder_survivors import survivors, survivorship_said


def test_a_left_out_line_is_counted_left_out_never_also_not_corrected() -> None:
    """R-RUNNER-575: AEP and VOD, neither on a list, and AEP left out for a hole: AEP is said
    once, as left out, and the lines not corrected are counted over the lines judged."""
    lines = [Line("AEP", "US", "USD", 1), Line("VOD", "LSE", "GBP", 1)]
    _, notes = survivors(["breakout_20_10"], lines, {})
    assert survivorship_said(notes, 2) == "survivorship: 2 of 2 lines not corrected, none guessed"
    hole = f"AEP (US): {LEFT_OUT}, 3 sessions no source holds (the greenkeeper's), the first "
    said = survivorship_said((*notes, hole + "2020-01-02", hole + "2021-03-04"), 2)
    assert said == (
        "survivorship: 1 of 1 lines not corrected, none guessed; 1 left out, a hole no source holds"
    )
