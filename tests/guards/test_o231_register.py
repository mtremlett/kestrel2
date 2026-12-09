"""EVERY O231 ITEM IS CARRIED (his Fri 4 Dec 11:4x, O232 (a): "how can we make sure we act on all?
can we add them into code? a gate?"). The elite review of 4 Dec (O231) named nine ways to build
faster, (a) to (i); he agreed to all nine. Each is written here beside what carries it: a PLAN box
id (its `{id: ...}` note), a test of this repository (`tests/<file>.py::test_<name>`), an
agreements G-row (`G01`), or the runner drive that fails on its breach (`drive_x`). An item with
none, a PLAN id no box has, or a test no file defines is an agreement in prose only, and prose
decays with every seat (canon Part C: a rule exists only as something that fails). The G-rows and
drives live on his PC, outside this repository, so here only their form is judged."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PLAN_ID = re.compile(r"\{id: ([a-z]+-[a-z0-9-]+)")
TEST = re.compile(r"(tests/[a-z0-9_/]+\.py)::(test_[a-z0-9_]+)")
G_ROW = re.compile(r"G\d\d")
DRIVE = re.compile(r"drive_[a-z0-9_]+")

#: O231's build-speed items, each beside what carries it
REGISTER: dict[str, tuple[str, str]] = {
    "a": ("the cure inside the claim: a lane's wall is its claim (O403 R2)", "drive_lanewall"),
    "b": ("no scribe: a box is ticked by the change that does it", "G22"),
    "c": ("the train batches every lane", "drive_batch"),
    "d": ("slots hold disjoint claims; hub files split", "G30"),
    "e": (
        "byte ceilings on PLAN, STATUS and DECISIONS, only falling",
        "tests/guards/test_ratchets.py::"
        "test_the_big_documents_stay_under_their_byte_ceilings_and_the_ceilings_only_fall",
    ),
    "f": ("a box already met on main is never handed out again", "drive_g35"),
    "g": ("a second BLOCK sets a box aside", "runner-set-aside"),
    "h": ("the runner's news says a subject once in 12 hours", "drive_newsonce"),
    "i": ("stale worktrees removed at a session's end", "runner-worktree-clean"),
}


def _defined(carrier: str) -> bool:
    """A test id whose file defines that test."""
    test = TEST.fullmatch(carrier)
    path = ROOT / test[1] if test else None
    return bool(test and path and path.is_file() and f"def {test[2]}(" in path.read_text("utf-8"))


def _uncarried(register: dict[str, tuple[str, str]], plan: str) -> list[str]:
    """Each item with no carrier, or a carrier that names nothing: a PLAN id no box has."""
    ids = set(PLAN_ID.findall(" ".join(plan.split())))
    faults = [f"item ({k}) is missing" for k in "abcdefghi" if k not in register]
    for item, (what, carrier) in sorted(register.items()):
        if not carrier.strip():
            faults.append(f"({item}) {what}: names no box id, test, G-row or drive")
        elif not (
            G_ROW.fullmatch(carrier)
            or DRIVE.fullmatch(carrier)
            or carrier in ids
            or _defined(carrier)
        ):
            faults.append(f"({item}) {what}: {carrier!r} is no PLAN box id nor a defined test")
    return faults


def test_every_o231_item_names_its_box_or_g_row() -> None:
    plan = (ROOT / "docs" / "PLAN.md").read_text(encoding="utf-8")
    faults = _uncarried(REGISTER, plan)
    assert not faults, f"O231 items carried by nothing that fails: {faults}"
