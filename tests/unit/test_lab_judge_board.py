"""The board's files: settings and marks dated before a strategy's first run (LAD-01)."""

from __future__ import annotations

from datetime import date

import pytest

from lab import judge_board as jb

RAN = date(2026, 12, 14)


def _file(day: date) -> dict[str, jb.Filed]:
    return {
        "trend blend": jb.Filed(
            "trend blend", day, (("lag", 21.0),), (("costs", (("floor", 0.0),)),)
        )
    }


def test_a_strategys_file_dated_after_its_first_run_is_refused() -> None:
    """Dated before the run: accepted. On or after it, or missing: refused with the name."""
    first = {"trend blend": RAN}
    early = _file(date(2026, 12, 13))
    assert jb.accept(early, first) == early
    for late in (RAN, date(2026, 12, 15)):
        with pytest.raises(jb.Refused, match="trend blend: file dated"):
            jb.accept(_file(late), first)
    with pytest.raises(jb.Refused, match="trend blend: no settings"):
        jb.accept({}, first)
