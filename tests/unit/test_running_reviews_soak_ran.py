"""The evening's count of the intraday strategies that ran, told as a machinery test."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

from test_running import MON, _desk
from test_running_say_soak import READY

from desk import running, running_notes


def _ran(root: Path, names: str, spans: tuple[str, ...] = ("5m",), back: int = 0) -> None:
    """Write each one-letter strategy into the soak's record, days back from today."""
    root.mkdir(exist_ok=True)
    day = (MON.date() - timedelta(days=back)).isoformat()
    rows = [f"{day},zoo_{name},{spans[n % len(spans)]}" for n, name in enumerate(names)]
    with (root / "intraday_soak.csv").open("a", encoding="utf-8") as out:
        out.write("\n".join(["day,strategy,span"] * (out.tell() == 0) + rows) + "\n")


def _told(root: Path) -> list[str]:
    desk, post = _desk(root)
    for hour in (21, 22):
        running._say(desk, MON.replace(hour=hour, minute=0), READY)
    return [str(c.args[0]) for c in post.call_args_list if " of 5" in str(c.args[0])]


def test_the_evening_says_how_many_intraday_strategies_ran_and_when_under_five(
    tmp_path: Path,
) -> None:
    _ran(tmp_path / "three", "abc")
    _ran(tmp_path / "three", "d", back=1)
    (words,) = _told(tmp_path / "three")
    assert "3 of 5" in words and "not evidence" in words, words
    _ran(tmp_path / "full", "abcde", ("1m", "5m", "60m"))
    assert not _told(tmp_path / "full")
    _ran(tmp_path / "none", "d", back=1)
    (none,) = _told(tmp_path / "none")
    assert "0 of 5" in none and "not evidence" in none, none
    (tmp_path / "on").mkdir()
    (tmp_path / "on" / running_notes.SOAK_ON).touch()
    (on,) = _told(tmp_path / "on")
    assert "0 of 5" in on and "not evidence" in on, on
    assert not _told(tmp_path / "off")
