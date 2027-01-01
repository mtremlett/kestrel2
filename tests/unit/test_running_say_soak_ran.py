"""The evening says how many intraday tests ran, of the five asked for."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

from test_running import MON, _desk
from test_running_say_soak import READY

from desk import running


def _ran(root: Path, names: list[tuple[str, int]], ago: int = 0) -> None:
    root.mkdir()
    day = (MON.date() - timedelta(days=ago)).isoformat()
    lines = ["day,strategy,span", *(f"{day},{name},{span}m" for name, span in names)]
    (root / "intraday_soak.csv").write_text("\n".join(lines) + "\n", "utf-8")


def _told(root: Path, *hours: int) -> list[str]:
    """The counts of tests the desk's message step says at each of these hours."""
    desk, post = _desk(root)
    for hour in hours:
        running._say(desk, MON.replace(hour=hour, minute=0), READY)
    return [str(c.args[0]) for c in post.call_args_list if " of 5" in str(c.args[0])]


def test_the_evening_says_how_many_intraday_tests_ran_of_five_and_which_spans_had_none(
    tmp_path: Path,
) -> None:
    four = [("zoo_a", 5), ("zoo_b", 5), ("zoo_c", 5), ("zoo_d", 15)]
    _ran(tmp_path / "four", four)
    (words,) = _told(tmp_path / "four", 21, 22)
    assert "4 of 5" in words and "none on 1m, 1h" in words and len(words) < 200, words
    _ran(tmp_path / "early", four)
    assert not _told(tmp_path / "early", 10, 19)  # London has shut by 19:00, New York has not
    full = [("zoo_a", 1), ("zoo_b", 5), ("zoo_c", 5), ("zoo_d", 5), ("zoo_e", 60)]
    _ran(tmp_path / "full", full)
    assert not _told(tmp_path / "full", 21)
    _ran(tmp_path / "narrow", [*full[1:], ("zoo_f", 5)])
    assert "5 of 5" in _told(tmp_path / "narrow", 21)[0]  # five ran, yet none on 1m
    _ran(tmp_path / "none", [])
    assert "0 of 5" in _told(tmp_path / "none", 21)[0]
    _ran(tmp_path / "stale", full, ago=3)
    assert "0 of 5" in _told(tmp_path / "stale", 21)[0]  # another day's tests are not today's
    assert not _told(tmp_path / "never", 21)  # no record has ever been kept
