"""RB-1181: the audit names a free daily price the broker was never shown to have refused."""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal
from pathlib import Path

from desk import audit, bars, lines
from desk.bars import Source
from desk.store import Bar

OLD, FIRST, SECOND = date(2026, 12, 29), date(2026, 12, 30), date(2026, 12, 31)


def _refused(path: Path, *days: date, who: str = "ibkr") -> None:
    held = {"symbol": "ABBV", "venue": "US", "source": Source.ARCHIVE.value}
    rows = [held | {"day": str(d), "why": [f"{who}: no data"]} for d in days]
    text = "".join(json.dumps(row) + "\n" for row in rows)
    path.with_suffix(".fallbacks.jsonl").write_text(text, encoding="utf-8")


def test_the_audit_names_a_free_day_with_no_refusal_of_the_broker(tmp_path: Path) -> None:
    """Three free days: one before the rule is checked, one refused by the broker, one not.
    The pound, a reference series and its twin are left out."""
    path = tmp_path / bars.LIVE
    with bars.writing(path, Source.ARCHIVE) as held:
        for line in (lines.held("US", "ABBV"), lines.POUND, lines.REFERENCE[0], lines.ADJUSTED[0]):
            days = (OLD, FIRST, SECOND) if line.symbol == "ABBV" else (FIRST,)
            price = Decimal("1.25") if line == lines.POUND else Decimal(100)
            held.days(line, [Bar(d, price, price, price, price, 1000) for d in days])
    _refused(path, FIRST)
    said = audit.audit(path)
    assert " 1 faults " in said, f"the free day the broker never refused is not named: {said}"
    assert "broker never refused" in said, said
    _refused(path, SECOND, who="archive")
    assert " 2 faults " in audit.audit(path), "only the broker's own refusal clears a day"
    _refused(path, FIRST, SECOND, who="IBKR paper")
    assert " 0 faults " in audit.audit(path), "a refusal kept since clears the day"
