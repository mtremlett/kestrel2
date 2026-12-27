"""A signal in a file of its own stands on the one list of parts with no edit to the list."""

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PART = """from lab.block_base import Block, Kind, Spot


class Planted(Block):
    def see(self, bar, holding):
        return False


PLANTED_BLOCKS = {{"{name}": Spot(Kind.ENTRY, Planted, {{}})}}
"""
ASK = "from lab.blocks import BLOCKS; print('planted_part' in BLOCKS, 'no_filter' in BLOCKS)"


def _listed(home: Path, name: str) -> subprocess.CompletedProcess[str]:
    """The list read in a copy of the product that holds one planted part file."""
    (home / "lab" / "block_own_planted.py").write_text(PART.format(name=name), encoding="utf-8")
    return subprocess.run(  # noqa: S603
        [sys.executable, "-c", ASK], cwd=home, capture_output=True, text=True, check=False
    )


def test_an_own_part_file_joins_the_list_by_itself_and_a_name_the_list_has_is_refused(
    tmp_path: Path,
) -> None:
    """RB-1033: the planted part is on the list beside the old ones; an old name is refused."""
    for part in ("desk", "lab"):
        shutil.copytree(ROOT / part, tmp_path / part, ignore=shutil.ignore_patterns("__pycache__"))
    got = _listed(tmp_path, "planted_part")
    assert got.stdout.split() == ["True", "True"], got.stdout + got.stderr[-300:]
    taken = _listed(tmp_path, "no_filter")
    assert taken.returncode != 0 and "no_filter" in taken.stderr
