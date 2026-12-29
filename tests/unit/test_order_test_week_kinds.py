"""The evening names the kinds of London line no clean order test traded this week."""

from __future__ import annotations

import csv
from datetime import datetime, time, timedelta
from pathlib import Path

from test_running import MON, _desk
from test_running_say_soak import READY

from desk import running_say, venues


def _week(data: Path, lines: tuple[str, ...], failed: tuple[str, ...] = ()) -> None:
    """Clean tests three days ago on lines, failed on failed, eight days old on 3LGO, IDTL."""
    day = MON.date() - timedelta(days=3)
    at = datetime.combine(day, time(9, 0), venues.uk_time(MON).tzinfo).isoformat()
    (data / "conformance").mkdir(parents=True)
    with (data / "conformance" / "soak.csv").open("w", encoding="utf-8", newline="") as out:
        rows = csv.writer(out)
        rows.writerow(("at", "market", "answer"))
        for line in ("3LGO", "IDTL"):  # too old to count
            said = f"CONFORMANCE London: 6 of 6 steps done on {line}, each recorded."
            rows.writerow(((datetime.fromisoformat(at) - timedelta(days=5)), "london", said))
        for line in lines:
            said = f"CONFORMANCE London: 6 of 6 steps done on {line}, each recorded."
            rows.writerow((at, "london", said))
        said = "CONFORMANCE New York: 6 of 6 steps done on AAPL, each recorded."
        rows.writerow((at, "us", said))  # a clean dollar line, not London's
        for line in failed:
            said = f"CONFORMANCE London: 5 of 6 steps done on {line}, FAILED: the sale."
            rows.writerow((at, "london", said))


def _untried(data: Path) -> list[str]:
    desk, post = _desk(data / "desk")
    for hour in (21, 22):
        running_say._say(desk, MON.replace(hour=hour, minute=30), READY)
    said = [str(c.args[0]).lower() for c in post.call_args_list]
    return [s for s in said if "not order-tested" in s]


def test_the_evening_names_the_kinds_of_london_line_no_clean_order_test_traded_this_week(
    tmp_path: Path,
) -> None:
    _week(tmp_path / "plain", ("VUSA",), failed=("3LGO",))
    told = _untried(tmp_path / "plain")
    assert len(told) == 1, f"the untried kinds were told {len(told)} times, not once"
    assert "geared" in told[0] and "dollar" in told[0] and "plain" not in told[0], told
    _week(tmp_path / "geared", ("VUSA", "3LGO"))
    (one,) = _untried(tmp_path / "geared")
    assert "dollar" in one and "geared" not in one, one
    _week(tmp_path / "all", ("VUSA", "3LGO", "IDTL"))
    assert not _untried(tmp_path / "all")
