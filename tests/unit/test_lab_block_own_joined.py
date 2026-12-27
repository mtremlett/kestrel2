"""A signal in a file of its own stands on the one list of parts with no edit to the list."""

import shutil
import subprocess
import sys
from pathlib import Path

from lab.block_own import own_parts
from lab.blocks import BLOCKS

ROOT = Path(__file__).resolve().parents[2]
PART = """from lab.block_base import Block, Kind, Spot


class Planted(Block):
    def see(self, bar, holding):
        return False


PLANTED_BLOCKS = {"NAME": Spot(Kind.ENTRY, Planted, {})}
"""
#: asked in a copy of the product: the planted part's place on the list, and each own part hidden
ASK = """from lab.block_own import own_parts
from lab.blocks import BLOCKS
own = own_parts()
print("planted_part" in BLOCKS, *sorted(n for n, spot in own.items() if BLOCKS.get(n) is not spot))
"""


def _told(home: Path, name: str) -> list[str]:
    """What the copy says of its list once a file of its own gives a part of that name."""
    planted = PART.replace("NAME", name)
    (home / "lab" / "block_own_planted.py").write_text(planted, encoding="utf-8")
    got = subprocess.run(  # noqa: S603
        [sys.executable, "-c", ASK], cwd=home, capture_output=True, text=True, check=False
    )
    assert got.returncode == 0, got.stderr[-300:]
    return got.stdout.split()


def test_an_own_part_file_joins_the_list_by_itself_and_a_name_the_list_has_is_refused(
    tmp_path: Path,
) -> None:
    """RB-1033: a planted file's part is on the list with no edit; one under a name the list has
    is hidden by the old part, so it is named here and never reaches main."""
    for part in ("desk", "lab"):
        shutil.copytree(ROOT / part, tmp_path / part, ignore=shutil.ignore_patterns("__pycache__"))
    assert _told(tmp_path, "planted_part") == ["True"]
    assert _told(tmp_path, "no_filter") == ["False", "no_filter"]
    assert [name for name, spot in own_parts().items() if BLOCKS.get(name) is not spot] == []
