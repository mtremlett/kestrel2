"""The rung map in `lab/ladder_map.py` (L2, R-RUNNER-571): the plan's eleven rungs and easing
4's twelfth, each named once to its module and its test, and every file named either there or
marked unbuilt; `lab/ladder.py`'s docstring holds none, so a new rung never edits the ladder."""

from __future__ import annotations

import json
import re
from importlib import import_module
from importlib.util import find_spec
from pathlib import Path

from lab import ladder, ladder_kept, ladder_map

ROOT = Path(__file__).parents[2]
MODULE, TEST = r"lab/\w+\.py", r"tests/unit/test_lab_\w+\.py"
#: `n name: module, test`, either file followed by ` (unbuilt)`, then ` - what it still owes`
ENTRY = re.compile(rf" *(\d+) ([^:]+): ({MODULE})( \(unbuilt\))?, ({TEST})( \(unbuilt\))?( - .+)?")


def test_the_map_names_its_rungs_once_each_to_files_there_or_marked_unbuilt() -> None:
    lines = list(ladder_map.rows())
    found = [ENTRY.fullmatch(line) for line in lines]
    unread = [line for line, entry in zip(lines, found, strict=True) if entry is None]
    assert not unread, f"not `n name: module, test`: {unread}"
    rungs = [entry.groups() for entry in found if entry is not None]
    assert [int(rung[0]) for rung in rungs] == list(range(1, 14)), "thirteen rungs, 1 to 13, once"
    for what, column in (("name", 1), ("test", 4)):
        seen = [rung[column] for rung in rungs]
        twice = sorted({one for one in seen if seen.count(one) > 1})
        assert not twice, f"two rungs with one {what}: {twice}"
    named = [pair for rung in rungs for pair in (rung[2:4], rung[4:6])]
    missing = sorted(
        {path for path, unbuilt in named if not unbuilt and not (ROOT / path).is_file()}
    )
    assert not missing, f"named as built and not there (build it, or mark it unbuilt): {missing}"


def test_rungs_built_counts_each_row_whose_module_declares_a_rung() -> None:
    """A row owes `no RUNG` exactly when its module declares none, so the map says built or not
    as the code does (`lab/folds.py` counted built while declaring none until 22 Nov); the count
    is rows, so rows 3 and 11 on `lab/rung_ci.py` are two rungs built (one module to 8 Dec)."""
    rows = re.findall(r"lab/(\w+)\.py, \S+( - no RUNG)?", "\n".join(ladder_map.rows()))
    wrong = [m for m, owed in rows if hasattr(import_module(f"lab.{m}"), "RUNG") == bool(owed)]
    assert not wrong, f"the map's built-or-not disagrees with the module's RUNG: {wrong}"
    assert ladder.rungs_built() == (6, 13)  #: costs, ci, regimes, cpcv, bootstrap, liquidity


def test_the_old_ladders_fit_and_one_bar_late_rungs_are_gone_and_its_map_ends_at_thirteen() -> None:
    """Root-blocker row 278: the stopped old ladder's fit-with-the-book and one-bar-late rungs,
    which no new rung takes code from, leave the lab so the new rungs have room under its limit."""
    gone = [m for m in ("lab.rung_fit", "lab.rung_late") if find_spec(m) is not None]
    assert not gone, f"old-ladder rungs no new rung ports from, still in lab/: {gone}"
    named = [row for row in ladder_map.rows() if "rung_fit" in row or "rung_late" in row]
    assert not named, f"the map still names them: {named}"
    assert [int(row.split()[0]) for row in ladder_map.rows()] == list(range(1, 14))


def test_the_ladders_docstring_holds_no_rung_map_so_a_new_rung_never_edits_it() -> None:
    """A new rung claims `lab/ladder_map.py`, never the ladder, the file most RUNGS cards claim
    (failure patterns 16 and 18, R-RUNNER-571)."""
    doc = ladder.__doc__ or ""
    assert "RUNG MAP" not in doc, "the rung map is back in lab/ladder.py's docstring"
    assert not [line for line in doc.splitlines() if ENTRY.fullmatch(line)], "a map row there"


def test_the_index_holds_offsets_only_and_a_cut_line_is_cut_off(tmp_path: Path) -> None:
    results = tmp_path / "r.jsonl"
    lines = [{"cell": ["a"], "n": 1}, {"cell": ["b"], "n": 2}, {"cell": ["a"], "n": 3}]
    body = b"".join(json.dumps(x).encode() + b"\n" for x in lines)
    results.write_bytes(body + b'{"cell": ["c"')
    kept = ladder_kept.Kept(results)
    assert kept.end == len(body)
    assert [r["n"] for r in kept.rows()] == [3, 2] and kept.get(("c",)) is None
    assert all(isinstance(v, tuple) for v in kept.at.values())
    assert ladder_kept.Kept(tmp_path / "none").end == 0
