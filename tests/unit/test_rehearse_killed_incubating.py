"""A rehearsed London round with both files planted: a strategy the KILLED file names that the
INCUBATE file also names buys nothing on either side, and the refusal is read by its name on the
morning's list (RB-1233)."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import pytest
from test_rehearse_stalls import scripted
from test_running import DIP, ID, MON, _desk

from desk import halt, incubation, rehearse, rounds

RULE = ID.split("-")[1]
INC_ID = ID.replace(RULE, f"inc_{RULE}")


def _lived(
    patch: pytest.MonkeyPatch, root: Path, killed: str, accepts: str
) -> tuple[rehearse.Lived, dict[str, str]]:
    """London's first round on a planted dip, the rule incubating on the dipped line and KILLED
    naming these; what it did and each refusal the morning's list holds, by order id."""
    desk, _ = _desk(root, IITU=DIP, AAPL=DIP, SMGB=DIP)
    (root / incubation.INCUBATE_ON).write_text(f"{RULE} IITU\n", encoding="utf-8")
    (root / rounds.KILLED_ON).write_text(killed, encoding="utf-8")
    scripted(patch, accepts=accepts, fills=False)
    lived = rehearse.lived(desk, MON, MON + timedelta(minutes=5))
    listed = halt.morning(root, MON.date()).values()
    return lived, {b.order_id: b.reason for blocked in listed for b in blocked}


def test_a_rehearsed_round_names_the_killed_incubating_strategy_it_refuses_to_buy_for(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    free, _ = _lived(monkeypatch, tmp_path / "free", "", ID)
    assert free.faults == () and ID in free.sent, "with no strategy killed the buy goes"

    barred, listed = _lived(monkeypatch, tmp_path / "killed", f"{RULE}\n", ID)
    assert barred.faults == () and barred.sent == (), f"a killed strategy bought: {barred.sent}"
    for name, strategy in ((ID, RULE), (INC_ID, f"inc_{RULE}")):
        assert f"{strategy} met its kill condition" in listed.get(name, ""), (name, listed)
