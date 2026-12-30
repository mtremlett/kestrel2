"""The evening names the order kinds no clean order test proved this week."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import Mock

from desk import conformance_parts, order_test_week

NOW = datetime(2026, 11, 16, 21, 30, tzinfo=UTC)
BOTH = (conformance_parts.UNFILLED_LIMIT, conformance_parts.RESTORED)


def _tape(data: Path, kind: str, days_ago: int, steps: tuple[str, ...], real: str = "done") -> None:
    home = data / "conformance"
    home.mkdir(parents=True, exist_ok=True)
    (data / "desk").mkdir(exist_ok=True)
    when = NOW.replace(hour=10, minute=0) - timedelta(days=days_ago)
    rows = ["at,step,real,pretend,it said"]
    rows += [f'{when.isoformat()},"{step}","{real}",done,' for step in steps]
    name = f"{kind}-london-{when:%Y%m%d-%H%M}.csv"
    (home / name).write_text("\n".join(rows) + "\n", "utf-8")
    (home / "soak.csv").write_text("at,market,answer\n", "utf-8")


def _told(data: Path) -> list[str]:
    post = Mock(return_value=1)
    for minutes in (0, 5):
        order_test_week.tell(data / "desk", NOW + timedelta(minutes=minutes), post)
    said = [str(call.args[0]) for call in post.call_args_list]
    return [words for words in said if "order kinds not proven" in words.lower()]


def test_the_evening_names_a_cancel_and_a_put_back_stop_no_clean_order_test_proved_this_week(
    tmp_path: Path,
) -> None:
    gaps = tmp_path / "gaps"
    _tape(gaps, "trades", 1, (conformance_parts.FIRST, conformance_parts.SALE))
    _tape(gaps, "failed", 2, BOTH)
    _tape(gaps, "trades", 10, BOTH)
    told = _told(gaps)
    assert len(told) == 1, f"the kinds not proven were told {len(told)} times, not once"
    assert "a cancelled order" in told[0] and "a stop put back" in told[0], told
    untried = conformance_parts.NO_FILL_UNTRIED
    _tape(tmp_path / "untried", "trades", 1, (conformance_parts.RESTORED,), untried)
    assert "a stop put back" in _told(tmp_path / "untried")[0], "an untried step proved its kind"
    _tape(tmp_path / "whole", "trades", 3, BOTH)
    assert not _told(tmp_path / "whole")
    assert not _told(tmp_path / "none"), "told with no order test tape kept"
