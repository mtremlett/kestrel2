"""A second login at the broker, rehearsed on a practice desk and dated by the full night."""

from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

from desk import command, drills, paper, placing, simcitycmd
from lab import feasibility

CASE = "second login"
#: the night of a bank holiday, when London is shut, then of two trading days
NIGHTS = [datetime(2026, 12, day, 23, 0, tzinfo=UTC) for day in (28, 29, 30)]
ASKED = ("restart", "lost broker link", "go flat")


def _dated(root: Path) -> list[str]:
    """The day of each second-login rehearsal on the record, in order."""
    path = root / drills.DRILLS_KEPT
    rows = path.read_text("utf-8").splitlines() if path.exists() else []
    return [row.split(",")[0] for row in rows if row.split(",")[1] == CASE]


def test_a_full_night_rehearses_a_second_login_and_a_buy_sent_or_held_wrongly_is_red(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    env, root = {"KESTREL2_DATA": str(tmp_path)}, tmp_path / command.ROOT
    root.mkdir(parents=True)
    monkeypatch.setattr(simcitycmd, "_lived", lambda *_: (False, "SIMCITY GREEN"))

    def night(at: datetime) -> tuple[int, str]:
        code = simcitycmd.main(["--full"], env, lambda: at)
        return code, capsys.readouterr().out

    for n, at in enumerate(NIGHTS, 1):
        code, said = night(at)
        assert code == 0, said
        days = [f"{one:%Y-%m-%d}" for one in NIGHTS[:n]]
        assert _dated(root) == days, "a full night rehearsed no second login"
        assert paper.prices_refused() is None, "the rehearsal's login was left on the real desk"
    assert tuple(name for name, _ in drills.DRILLS) == ASKED, "the A-GATE's own drills moved"
    gate = feasibility.GATE_DRILLS
    assert gate == (*ASKED, "restore a backup"), "the A-GATE asks another drill"

    sends, holds = (lambda *_: None), (lambda *_: "no price is given: another login")
    for broken in (sends, holds):  #: the account's own send asks nothing, then never lets go
        monkeypatch.setattr(placing, "buy_hold", SimpleNamespace(why=broken))
        code, said = night(NIGHTS[-1])
        assert code != 0 and f"DRILL BROKEN, {CASE}" in said, said
        assert said.count("DRILL BROKEN") == 1, said
        assert _dated(root) == days, "a broken rehearsal was dated as passed"
        assert paper.prices_refused() is None, "a broken rehearsal left its login behind"
