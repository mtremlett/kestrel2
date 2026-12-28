"""The store audit reads nothing for a span it never judges (RB-603)."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from desk import audit, bars, venues
from desk.lines import LINES
from desk.spans import Timed
from desk.store import Bar


def test_a_span_the_audit_never_judges_costs_it_no_read_of_the_store(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A line's day is summed once; its hour and its minute, told as not audited, are not, on the
    first run and on the next, and the line of words stays the same to the letter."""
    store, ten, line = tmp_path / "bars.db", Decimal(10), LINES[0]
    hour = datetime(2026, 12, 8, 15, tzinfo=UTC)
    with bars.writing(store) as held:
        held.daily(line, [Bar(date(2026, 12, 8), ten, ten + 1, ten - 1, ten, 5)])
        for span in ("1h", "1m"):
            held.timed(line, span, [Timed(span, hour, ten, ten + 1, ten - 1, ten, 5)])
    summed: list[str] = []
    real = audit._fingerprint

    def spy(path: Path, venue: str, symbol: str, span: str) -> list[Any]:
        summed.append(span)
        return real(path, venue, symbol, span)

    monkeypatch.setattr(audit, "_fingerprint", spy)
    said = [audit.audit(store), audit.audit(store)]
    assert summed == [bars.DAILY, bars.DAILY], f"rows summed for spans never judged: {summed}"
    assert said[0] == said[1] and said[0].startswith("bars audit: 3 lines, 1 bars")
    assert "2 lines not audited" in said[0]
    with bars.writing(other := tmp_path / "other" / "bars.db") as held:
        held.timed(line, "1h", [Timed("1h", hour, ten, ten + 1, ten - 1, ten, 5)])
    monkeypatch.delitem(venues.RULES, line.venue)
    with pytest.raises(ValueError, match="no calendar"):  # a venue with none is never passed over
        audit.audit(other)
