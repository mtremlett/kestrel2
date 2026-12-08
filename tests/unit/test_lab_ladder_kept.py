"""The ladder's results file is opened once to compact it and once to read every row, whatever
its cells: EPON's 41,200 cells were one open each (pattern 26)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import IO, Any

import pytest

from lab import ladder_kept


@pytest.mark.parametrize("cells", [3, 300])
def test_compacting_the_results_file_opens_it_once_whatever_the_cells(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, cells: int
) -> None:
    file = tmp_path / "set.jsonl"
    old = [{"cell": [str(c)], "n": n} for n in range(3) for c in range(cells)]
    file.write_bytes(b"".join(json.dumps(r).encode() + b"\n" for r in old) + b'{"cell": ["cut')
    kept = ladder_kept.Kept(file)
    last = [kept.get(k) for k in kept.at]
    opened: list[Path] = []
    real = Path.open

    def counted(self: Path, *args: Any, **kwargs: Any) -> IO[Any]:
        opened.append(self)
        return real(self, *args, **kwargs)  # type: ignore[no-any-return]

    monkeypatch.setattr(Path, "open", counted)
    kept.compact()
    assert opened.count(file) == 1  #: read once; its index rebuilt from what was written
    assert list(kept.rows()) == last and opened.count(file) == 2  #: every row, one open
    monkeypatch.undo()
    again = ladder_kept.Kept(file)
    assert (again.at, again.end, again.lines) == (kept.at, kept.end, cells)
    assert file.read_bytes().count(b"\n") == cells and len(file.read_bytes()) == kept.end
