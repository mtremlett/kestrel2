"""simcitycmd: fresh seeds are lived by one run, the one that keeps each failing world."""

import json
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import NoReturn

import pytest

from desk import command, keeper, simcity, simcitycmd

NOW = datetime(2025, 11, 17, 22, 0, tzinfo=UTC)


def test_one_run_of_fresh_seeds_is_left_and_the_other_is_refused_taking_no_block(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """--soak is refused in the usage's words and lives nothing; --more then takes the first block
    and keeps each failing seed; the command's file is at least thirteen lines under its 410."""

    def begins(*_a: object, **_k: object) -> NoReturn:
        raise RuntimeError("a planted death")

    monkeypatch.setattr(simcitycmd, "BLOCK", 2)
    monkeypatch.setattr(keeper, "saved", lambda *_: ({}, frozenset()))
    monkeypatch.setattr(command, "rates", lambda *_: {"GBP": Decimal(1)})
    monkeypatch.setattr(simcity, "run", begins)
    env = {"KESTREL2_DATA": str(tmp_path)}

    with pytest.raises(SystemExit) as refused:
        simcitycmd.main(["--soak"], env, lambda: NOW)
    answer = str(refused.value)
    assert answer == simcitycmd.USAGE and "--soak" not in answer
    assert "--full" in answer and "--more" in answer
    assert list(tmp_path.iterdir()) == [], "the refused run wrote something"

    assert simcitycmd.main(["--more"], env, lambda: NOW) == 1, "a failing seed is code 1"
    for name, key in ((simcitycmd.FAILING, "seed"), (simcitycmd.SOAKED, "first")):
        lines = (tmp_path / name).read_text(encoding="utf-8").splitlines()
        assert [json.loads(x)[key] for x in lines] == ([100, 101] if key == "seed" else [100])

    lines = Path(simcitycmd.__file__).read_text(encoding="utf-8").splitlines()
    assert len(lines) <= 397, f"the command's file is {len(lines)} lines"
