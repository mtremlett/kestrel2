"""The evening names the parts of the session no clean order test reached this week."""

from __future__ import annotations

from datetime import datetime, time, timedelta
from pathlib import Path

from test_running import MON, _desk
from test_running_say_soak import READY

from desk import running_say, venues

LONDON = (time(9, 0), time(12, 0), time(15, 0))
US = (time(15, 0), time(17, 30), time(20, 0))
CLEAN = '"6 steps done on VUSA, account as found."'


def _at(days_ago: int, hour: time) -> str:
    day = MON.date() - timedelta(days=days_ago)
    return datetime.combine(day, hour, venues.uk_time(MON).tzinfo).isoformat()


def _week(data: Path, london: tuple[int, ...], us: tuple[int, ...]) -> None:
    """The order tests' ledger, in its folder beside the desk's."""
    rows = ["at,market,answer"]
    for market, hours, parts in (("london", LONDON, london), ("us", US, us)):
        rows += [f"{_at(3, hours[part])},{market},{CLEAN}" for part in parts]
    rows.append(f'{_at(3, LONDON[2])},london,"6 steps done on VUSA, FAILED: the sale."')
    rows.append(f"{_at(10, LONDON[1])},london,{CLEAN}")
    (data / "conformance").mkdir(parents=True)
    (data / "conformance" / "soak.csv").write_text("\n".join(rows) + "\n", "utf-8")


def _gaps(data: Path, hours: tuple[int, ...]) -> list[str]:
    desk, post = _desk(data / "desk")
    for hour in hours:
        running_say._say(desk, MON.replace(hour=hour, minute=30), READY)
    said = [str(c.args[0]) for c in post.call_args_list]
    return [s for s in said if "no clean order test" in s.lower()]


def test_the_evening_names_each_part_of_the_session_no_clean_order_test_reached_this_week(
    tmp_path: Path,
) -> None:
    _week(tmp_path / "gaps", (0,), (0, 2))
    assert not _gaps(tmp_path / "gaps", (20,)), "told before New York shut"
    told = _gaps(tmp_path / "gaps", (21, 22))
    assert len(told) == 1, f"the week's unproven parts were told {len(told)} times, not once"
    for named in ("London middle", "London close", "New York middle"):
        assert named in told[0], told
    for proven in ("London open", "New York open", "New York close"):
        assert proven not in told[0], told
    _week(tmp_path / "whole", (0, 1, 2), (0, 1, 2))
    assert not _gaps(tmp_path / "whole", (21,))
    assert not _gaps(tmp_path / "none", (21,)), "told with no order test on record"
