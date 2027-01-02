"""The walk that finds a strategy's own signals: each file of the folder named block_own_."""

from pathlib import Path

import pytest

from lab.block_own import own_parts

PART = """from lab.block_base import Block, Kind, Spot


class Never(Block):
    def see(self, bar, holding):
        return False


{table} = {{{names}}}
"""


def _plant(folder: Path, name: str, *parts: str) -> None:
    """A part file of the folder whose one table holds these parts."""
    names = ", ".join(f'"{part}": Spot(Kind.ENTRY, Never, {{}})' for part in parts)
    text = PART.format(table=f"{name.upper()}_BLOCKS", names=names)
    (folder / f"block_own_{name}.py").write_text(text, encoding="utf-8")


def test_the_walk_finds_every_part_of_every_own_file_and_refuses_a_double_or_empty_one(
    tmp_path: Path,
) -> None:
    """RB-1033: many builders add signals at once, each in a file of its own."""
    assert dict(own_parts(tmp_path)) == {}
    _plant(tmp_path, "one", "first_part", "second_part")
    _plant(tmp_path, "two", "third_part")
    (tmp_path / "block_other.py").write_text("raise ValueError('never read')\n", encoding="utf-8")
    assert set(own_parts(tmp_path)) == {"first_part", "second_part", "third_part"}
    _plant(tmp_path, "three", "third_part")
    with pytest.raises(ValueError, match="third_part"):
        own_parts(tmp_path)
    _plant(tmp_path, "three")
    with pytest.raises(ValueError, match="block_own_three"):
        own_parts(tmp_path)


def test_one_name_in_two_tables_of_one_own_file_is_refused_by_name_and_file(
    tmp_path: Path,
) -> None:
    """RB-1083: two tables of one own file giving one name kept the last in silence."""
    _plant(tmp_path, "aliased", "aliased_part")
    path = tmp_path / "block_own_aliased.py"
    path.write_text(path.read_text("utf-8") + "SAME = ALIASED_BLOCKS\n", encoding="utf-8")
    assert set(own_parts(tmp_path)) == {"aliased_part"}
    _plant(tmp_path, "twice", "twice_named")
    path = tmp_path / "block_own_twice.py"
    other = 'OTHER = {"twice_named": Spot(Kind.EXIT, Never, {})}\n'
    path.write_text(path.read_text("utf-8") + other, encoding="utf-8")
    with pytest.raises(ValueError, match="twice_named.*block_own_twice"):
        own_parts(tmp_path)
