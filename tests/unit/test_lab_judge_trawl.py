"""Each winner of the wide search is judged by the new ladder at its own luck mark."""

import json
from pathlib import Path
from typing import Any

import pytest

from lab import judge_final, judge_luck, judge_trawl, judge_tries

TRIES = 100_000


def test_each_trawl_winner_is_judged_by_the_new_ladder_at_the_mark_its_own_tries_set(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    row: dict[str, object] = dict(line="ISF.LSE", row="breakout", rule="breakout_20_10")
    row |= dict(setting=["20", "10"], depth=1, trials=TRIES, chance=0.99, yearly=1.5)
    row |= dict(worst_in=None, worst_out=None)
    (tmp_path / "trawl-winners.json").write_text(json.dumps({"winners": [row]}), encoding="utf-8")
    marks: list[float] = []
    read = judge_luck.read

    def spy(*args: Any) -> Any:
        marks.append(args[3])
        return read(*args)

    monkeypatch.setattr(judge_luck, "read", spy)
    market = judge_final.crashed(3, 0.0, judge_final.SHORT_YEARS)
    got = judge_trawl.judged(tmp_path, lambda _: market)
    bar = judge_tries.mark(TRIES)
    assert bar > judge_tries.FLOOR_MARK and set(marks) == {bar}
    assert [(g.line, g.mark, g.final.verdict) for g in got] == [
        ("ISF.LSE", bar, judge_final.Verdict.REFUSED)
    ]
