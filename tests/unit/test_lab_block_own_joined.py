"""A signal in a file of its own stands on the one list of parts with no edit to the list."""

import shutil
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path

from lab.block_base import Spot
from lab.block_own import own_parts
from lab.blocks import BLOCKS

ROOT = Path(__file__).resolve().parents[2]
PART = """from lab.block_base import Block, Kind, Spot


class Planted(Block):
    def see(self, bar, holding):
        return False


PLANTED_BLOCKS = {"planted_part": Spot(Kind.ENTRY, Planted, {})}
"""
ASK = "from lab.blocks import BLOCKS; print('planted_part' in BLOCKS, 'no_filter' in BLOCKS)"


def _hidden(own: Mapping[str, Spot], listed: Mapping[str, Spot]) -> list[str]:
    """Each own part the list does not give as its own file does: missing, or under a name taken."""
    return sorted(name for name, spot in own.items() if listed.get(name) is not spot)


def test_an_own_part_file_joins_the_list_by_itself_and_a_name_the_list_has_is_refused(
    tmp_path: Path,
) -> None:
    """RB-1033: a planted file's part is on the list with no edit; a name taken is told."""
    for part in ("desk", "lab"):
        shutil.copytree(ROOT / part, tmp_path / part, ignore=shutil.ignore_patterns("__pycache__"))
    (tmp_path / "lab" / "block_own_planted.py").write_text(PART, encoding="utf-8")
    got = subprocess.run(  # noqa: S603
        [sys.executable, "-c", ASK], cwd=tmp_path, capture_output=True, text=True, check=False
    )
    assert got.stdout.split() == ["True", "True"], got.stdout + got.stderr[-300:]
    own = own_parts()
    taken = {"no_filter": next(iter(own.values()))}
    assert _hidden(taken, BLOCKS) == ["no_filter"], "a planted part under a name the list has"
    assert _hidden(own, BLOCKS) == []
