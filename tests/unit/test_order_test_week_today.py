"""The evening says which parts of the day's sessions a clean order test proved today."""

from __future__ import annotations

from datetime import datetime, time, timedelta
from pathlib import Path

from test_running import MON, _desk
from test_running_say_soak import READY

from desk import running_say, venues

CLEAN = '"6 steps done on VUSA, account as found."'
FAILED = '"6 steps done on VUSA, FAILED: the sale."'


def _row(days_ago: int, hour: time, market: str, said: str) -> str:
    day = MON.date() - timedelta(days=days_ago)
    at = datetime.combine(day, hour, venues.uk_time(MON).tzinfo).isoformat()
    return f"{at},{market},{said}"


def _today(data: Path, rows: list[str]) -> list[str]:
    """What is said of today's proofs by two steps after New York shut."""
    (data / "conformance").mkdir(parents=True)
    ledger = "\n".join(["at,market,answer", *rows]) + "\n"
    (data / "conformance" / "soak.csv").write_text(ledger, "utf-8")
    desk, post = _desk(data / "desk")
    for hour in (21, 22):
        running_say._say(desk, MON.replace(hour=hour, minute=30), READY)
    said = [str(c.args[0]) for c in post.call_args_list]
    return [s for s in said if "proven today" in s.lower()]


def test_the_evening_says_which_parts_of_the_day_a_clean_order_test_proved_today_or_none(
    tmp_path: Path,
) -> None:
    rows = [
        _row(0, time(9, 0), "london", CLEAN),
        _row(0, time(15, 0), "london", FAILED),
        _row(0, time(17, 30), "us", CLEAN),
    ]
    told = _today(tmp_path / "some", rows)
    assert len(told) == 1, f"today's proofs were told {len(told)} times, not once"
    assert "London open" in told[0] and "New York middle" in told[0], told
    for unproven in ("London middle", "London close", "New York open", "New York close"):
        assert unproven not in told[0], told
    none = _today(tmp_path / "old", [_row(3, time(9, 0), "london", CLEAN)])
    assert len(none) == 1 and "none" in none[0].lower() and "London" not in none[0], none
