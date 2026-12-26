"""Contract: an author row names eight points, and bears his name only if it matches."""

from __future__ import annotations

import pytest


def test_an_author_row_names_its_eight_points_and_a_named_rule_that_differs_is_refused() -> None:
    """A same row passes; a differing one needs after the author; a missing stop is named."""
    from lab.share_authors import POINTS, Point, Row

    assert len(POINTS) == 8
    same = {p: Point.SAME for p in POINTS}
    Row("Luk breakout", "Luk", same)
    differs = same | {"bars": Point.DIFFERENT}
    with pytest.raises(ValueError, match="Luk"):
        Row("Luk breakout", "Luk", differs)
    Row("leader breakout, daily (after Luk)", "Luk", differs)
    Row("leader breakout, daily", "Luk", same | {"stop": Point.OPEN})
    with pytest.raises(ValueError, match="stop"):
        Row("Luk breakout", "Luk", {p: v for p, v in same.items() if p != "stop"})
    with pytest.raises(ValueError, match="bars"):
        Row("Luk breakout", "Luk", same | {"bars": "different"})  # type: ignore[dict-item]
    with pytest.raises(ValueError, match="colour"):
        Row("Luk breakout", "Luk", same | {"colour": Point.SAME})
