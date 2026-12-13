"""The new ladder's command: no set of real prices starts while a planted world has no answer."""

from pathlib import Path

import pytest

from lab import judge
from lab.judge import Rate, main
from lab.worlds import PLANTS


def test_no_set_of_real_prices_starts_while_one_planted_world_has_no_right_answer_yet(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Every column empty: the command names each, refuses with exit 2 and reads nothing; a cell
    filled leaves its world out of its column's line; a wrong cell is named, a bad one cannot be."""
    assert main([str(tmp_path / "never read")]) == 2
    said = capsys.readouterr().out
    assert all(f"{rung}: no rate yet for edge_1.0" in said for rung in judge.COLUMNS_OF_RUNGS)
    assert main([]) == 1
    names = [p.name for p in PLANTS]
    full = {
        r: {n: Rate(0.9 if n.startswith("edge") else 0.0, 200) for n in names}
        for r in judge.COLUMNS_OF_RUNGS
    }
    assert judge.refusals(full) == []
    full["luck"]["none"] = Rate(0.2, 200)
    full["costs"]["edge_0.4"] = None  # type: ignore[assignment]
    assert judge.refusals(full) == [
        "costs: no rate yet for edge_0.4",
        "luck: a rate over 5% for none",
    ]
    full["luck"]["none"], full["costs"]["edge_0.4"] = Rate(0.0, 200), Rate(0.9, 200)
    with pytest.raises(NotImplementedError):
        main(["x"], full)
    with pytest.raises(ValueError, match="no cell"):
        Rate(1.5, 10)
