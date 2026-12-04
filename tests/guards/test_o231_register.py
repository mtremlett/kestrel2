"""The O231 build-speed register: every item (a) to (i) is carried by a box or a G-row."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ITEMS = list("abcdefghi")
BOX_ID = re.compile(r"\{id: ([a-z0-9-]+)")
G_ROW = re.compile(r"G\d+")


def _faults(rows: list[list[str]], plan_ids: set[str]) -> list[str]:
    """Why a register is refused: an item missing, or a row with no id, or an id not in PLAN."""
    faults = [f"item ({i}) has no row" for i in ITEMS if i not in [r[0] for r in rows]]
    for item, carrier, *_ in rows:
        if not carrier:
            faults.append(f"item ({item}) names no box or G-row")
        elif carrier not in plan_ids and not G_ROW.fullmatch(carrier):
            faults.append(f"item ({item}) names {carrier}, not an id in PLAN")
    return faults


def _register() -> list[list[str]]:
    lines = (ROOT / "tests" / "guards" / "o231.tsv").read_text(encoding="utf-8").splitlines()
    return [(line.split("\t") + ["", ""])[:3] for line in lines[1:] if line.strip()]


def test_every_o231_item_names_its_box_or_g_row() -> None:
    """Each O231 item (a)-(i) is beside the PLAN box id or G-row that carries it."""
    plan = set(BOX_ID.findall((ROOT / "docs" / "PLAN.md").read_text(encoding="utf-8")))
    assert not _faults(_register(), plan)


def test_a_register_row_with_no_id_or_a_stranger_is_refused() -> None:
    """Driven red: an item without a row, without an id, or naming an id PLAN lacks."""
    rows = [["a", "", ""], ["b", "no-such-box", ""], ["c", "G44", ""]]
    got = _faults(rows, {"real-box"})
    assert "item (a) names no box or G-row" in got
    assert "item (b) names no-such-box, not an id in PLAN" in got
    assert "item (i) has no row" in got
    assert not any("(c)" in f for f in got)
