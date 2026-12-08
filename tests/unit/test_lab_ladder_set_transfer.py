"""Set 2 tells the transfer study it read by the day, code and run that made it."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from lab import transfer
from lab.ladder_set_transfer import transferred

MADE = datetime(2026, 12, 8, 12, tzinfo=UTC)


def test_set_two_names_the_day_and_run_of_the_study_it_tells(tmp_path: Path) -> None:
    rows = (transfer.Row("a", None, (), "X on US", None, "PASS"),)
    _, data = transfer.dated(*transfer.report(transfer.Study(rows, 0, 0), 1), MADE)
    (tmp_path / transfer.FOLDER).mkdir(parents=True)
    study = tmp_path / transfer.FOLDER / f"{transfer.NAME}.json"
    for stamp in ("made", "code", "run"):  #: no stamp, or an empty one: refused by name, untold
        for cut in ({k: v for k, v in data.items() if k != stamp}, data | {stamp: ""}):
            study.write_text(json.dumps(cut))
            with pytest.raises(SystemExit, match=f"{study.name}.* names no day, code and run"):
                transferred(tmp_path)
    study.write_text(json.dumps(data))
    said = transferred(tmp_path)
    stamp = f"made {MADE.isoformat()}, code {data['code'][:12]}, run {data['run'][:12]}"
    assert said.startswith(f"set TRANSFER (PRE-REVIEW, {stamp}): 1 lines")
    assert f"none goes forward (PRE-REVIEW, {stamp}, never a verdict)" in said.splitlines()[-1]
