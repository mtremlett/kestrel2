"""RB-1118: the best of each kind of weather are written where the desk can read them."""

from __future__ import annotations

import json
from datetime import timedelta
from pathlib import Path

import pytest
from test_lab_judge_top import BLEND, DAYS, NOW, _answer
from test_lab_judge_top_four_kinds import CLIMB, ENDS, KINDS, _door

from desk.command import ROOT
from lab import death_watch, judge_counted, judge_top


def test_each_kinds_best_and_the_places_it_lacks_are_written_for_the_desk(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    judge_counted.keep(tmp_path, judge_counted.mark(), {}, (), NOW)
    (tmp_path / ROOT).mkdir()
    _answer(tmp_path, BLEND, "luck")
    kept = tmp_path / ROOT / "weather_choice.json"
    for end in ("up", "down"):
        judge_top.main(tmp_path, _door(end), NOW)
        assert kept.is_file(), "no file the desk can read was written"
        said = json.loads(kept.read_text(encoding="utf-8"))
        last = DAYS[0] + timedelta(CLIMB[0] + ENDS[end][0])
        assert (said["day"], said["weather"]) == (last.isoformat(), end)
        assert set(said["best"]) == KINDS and said["best"]["up"] == [BLEND]
        assert said["needs"] == {kind: 5 - len(said["best"][kind]) for kind in KINDS}
        assert said["needs"]["up"] == 4 and 5 in said["needs"].values()
        assert said["proved"] is False, "no attack run is kept, so the ladder is not proved"
    before = kept.read_bytes()
    monkeypatch.setattr(death_watch, "told", lambda *_: 1 / 0)
    with pytest.raises(ZeroDivisionError):
        judge_top.main(tmp_path, _door("up"), NOW)
    assert kept.read_bytes() == before, "a run that fails leaves the file before it"
