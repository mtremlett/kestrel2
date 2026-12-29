"""Go flat, rehearsed on a practice desk and dated by the full night."""

from datetime import UTC, datetime
from pathlib import Path

import pytest

from desk import command, goflat, simcitycmd

#: before the open, in market hours and after the close, each of its own day
HOURS = [datetime(2026, 12, *on, 30, tzinfo=UTC) for on in ((21, 5), (22, 9), (23, 23))]
LATER = datetime(2026, 12, 29, 23, 0, tzinfo=UTC)


def _dated(root: Path) -> list[str]:
    """The day of each go-flat drill on the record, in order."""
    path = root / "drills_kept.csv"
    rows = path.read_text("utf-8").splitlines() if path.exists() else []
    return [row.split(",")[0] for row in rows if row.split(",")[1] == "go flat"]


def test_a_full_night_goes_flat_on_a_practice_desk_and_a_go_flat_that_sells_nothing_is_red(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    env, root = {"KESTREL2_DATA": str(tmp_path)}, tmp_path / command.ROOT
    root.mkdir(parents=True)
    monkeypatch.setattr(simcitycmd, "_lived", lambda *_: (False, "SIMCITY GREEN"))
    for n, at in enumerate(HOURS, 1):
        assert simcitycmd.main(["--full"], env, lambda now=at: now) == 0  # type: ignore[misc]
        days = [f"{one:%Y-%m-%d}" for one in HOURS[:n]]
        assert _dated(root) == days, "a full night rehearsed no go flat"
    assert not (root / goflat.FLAG).exists(), "the real desk was told to go flat"
    assert goflat.called(root) is None, "the real desk was halted"

    capsys.readouterr()
    monkeypatch.setattr(goflat, "_held", lambda *_: [])  #: go flat broken inside: nothing sold
    assert simcitycmd.main(["--full"], env, lambda: LATER) != 0, "a go flat that sold nothing"
    assert "DRILL BROKEN, go flat" in capsys.readouterr().out
    assert _dated(root) == days, "a broken drill was dated as passed"
