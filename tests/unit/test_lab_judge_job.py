from datetime import date
from pathlib import Path

import pytest

from lab import judge_board as jb
from lab import judge_job


def test_an_open_door_has_the_board_judge_the_real_book_and_a_shut_one_judges_none(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The ladder job's one pass: once the door's check is open, the board's own command judges
    every strategy of the real book on the store's prices under the data folder, keeping each
    cell and final answer there, its rows said; a shut door raises and the board is not asked."""
    asked: list[tuple[date, object, object, object]] = []

    def board(_door: object, judged: date, **given: object) -> tuple[str, ...]:
        store = given.get("store")
        asked.append((judged, given.get("keep"), getattr(store, "root", None), given.get("only")))
        return ("dual momentum: span yes", "holding US shares: compounded 1.00%")

    monkeypatch.setattr(jb, "command", board)
    day = date(2026, 12, 21)
    said = judge_job.run(tmp_path, day, lambda: None)
    assert said == ("dual momentum: span yes", "holding US shares: compounded 1.00%")
    assert asked == [(day, tmp_path, tmp_path / "judge_kept", None)]

    def shut() -> None:
        raise ValueError("door shut: luck on the market with no edge")

    with pytest.raises(ValueError, match="door shut"):
        judge_job.run(tmp_path / "shut", day, shut)
    assert len(asked) == 1 and not (tmp_path / "shut" / "judge_kept").exists()
