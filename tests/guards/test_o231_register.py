"""O231'S BUILD-SPEED ITEMS ARE ACTED ON (O232 (a), his 4 Dec 11:4x: "how can we make sure we
act on all? can we add them into code? a gate?"). `o231.tsv` sets each of O231's items (a) to
(i) beside the docs/PLAN.md box id or the agreements G-row that carries it. A row naming no
carrier, or a box id PLAN does not hold, is refused. An item with no row is one the
coordinator has still to card; those are named here and their number only falls."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
REGISTER = Path(__file__).with_name("o231.tsv")
ITEMS = tuple("abcdefghi")
G_ROW = re.compile(r"G\d{2}")
BOX_ID = re.compile(r"\{id: ([\w-]+)")
#: 7 Dec: no PLAN box or G-row carries (e) the documents' byte caps or (h) one counted
#: coordinator news line. Carding one moves it from here into o231.tsv; never added to.
UNCARDED = {"e", "h"}


def _rows(text: str) -> dict[str, str]:
    rows: dict[str, str] = {}
    for n, line in enumerate(text.splitlines()[1:], 2):
        item, carrier = ([*line.split("\t"), ""])[:2]
        assert (
            item in ITEMS and item not in rows
        ), f"o231.tsv line {n}: {item!r} is not one of (a)-(i) once"
        assert carrier.strip(), f"o231.tsv line {n}: item ({item}) names no PLAN box id or G-row"
        rows[item] = carrier.strip()
    return rows


def _unknown(rows: dict[str, str], plan: str) -> list[str]:
    ids = set(BOX_ID.findall(plan))
    return sorted(f"({i}) {c}" for i, c in rows.items() if not G_ROW.fullmatch(c) and c not in ids)


def test_an_o231_row_with_no_id_is_refused() -> None:
    with pytest.raises(AssertionError, match="names no PLAN box id"):
        _rows("item\tcarrier\twhat\na\t\tthe cure inside the claim")
    assert _unknown({"a": "no-such-box", "b": "G01"}, "{id: real-box; files: x}") == [
        "(a) no-such-box"
    ]


def test_every_carded_o231_item_names_a_box_in_plan_or_a_g_row() -> None:
    rows = _rows(REGISTER.read_text(encoding="utf-8"))
    plan = (ROOT / "docs" / "PLAN.md").read_text(encoding="utf-8")
    assert (
        _unknown(rows, plan) == []
    ), f"o231.tsv names a box PLAN does not hold: {_unknown(rows, plan)}"
    left = set(ITEMS) - set(rows)
    assert left == UNCARDED, (
        f"O231 items with no carrier are {sorted(left)}, the register allows {sorted(UNCARDED)}: "
        "card a new one, or take a carded one out of UNCARDED"
    )
