"""The ladder's results file is opened once to compact it and once to read every row, whatever
its cells: EPON's 41,200 cells were one open each (pattern 26)."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import IO, Any

import pytest
from test_lab_ladder import (  # noqa: F401 - used by name
    AAPL,
    EDGE,
    ISF,
    NOISE,
    VUSA,
    _door,
    _rows,
    _set,
    shares_once,
)

from lab import cell, ladder, ladder_kept, tape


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


def test_a_grown_register_and_a_changed_later_rung_judge_no_first_rung_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    book, todo, now = {VUSA: EDGE, ISF: NOISE}, _set(VUSA, ISF), datetime(2026, 12, 12, tzinfo=UTC)
    calls: list[str] = []
    real = tape.remembered

    def counted(text: str, judge: Any) -> Any:
        def asked() -> Any:
            calls.append(next(s for s in ("VUSA", "ISF", "AAPL") if s in text.splitlines()[3]))
            return judge()

        return real(text, asked)

    monkeypatch.setattr(tape, "remembered", counted)
    ladder.run(tmp_path / "first", _door(book), {}, todo, lambda: now)
    assert sorted(calls) == ["ISF", "VUSA"]
    calls.clear()
    monkeypatch.setitem(cell.RUNGS, "lab.rung_costs", "a later rung, edited")  #: every key moves
    more = _set(VUSA, ISF, AAPL)  #: the register grows by one trial: the count moves too
    ladder.run(tmp_path / "first", _door(book), {}, more, lambda: now)
    assert calls == []
    ladder.run(tmp_path / "bare", _door(book), {}, more, lambda: now)  #: a pass that kept nothing
    assert sorted(calls) == ["ISF", "VUSA"]
    assert _rows(tmp_path / "first")[-3:] == _rows(tmp_path / "bare")[-3:]
    calls.clear()
    book[ISF] = (*NOISE[:100], replace(NOISE[100], volume=7), *NOISE[101:])
    ladder.run(tmp_path / "first", _door(book), {}, more, lambda: now)
    assert calls == ["ISF"]  #: one line's bar changed: that line alone
