"""The four-line holding's gains kept by day, so a pot of books can be judged on the same days."""

import json
from datetime import date
from decimal import Decimal
from pathlib import Path
from statistics import stdev

import pytest
from test_lab_balanced_replay import DAYS, RATES, SWINGS, _bars, _door

from desk.store import Bar
from lab import balanced_replay


def test_the_replay_keeps_each_days_gain_of_the_whole_pot_once_beside_its_answer(
    tmp_path: Path,
) -> None:
    """One gain a session from the day after the first held to the last, whose yearly swing is the
    one the answer tells; an answer kept before without them gets them; never written over."""
    held = {symbol: _bars(swing) for symbol, swing in SWINGS.items()}
    door, path = _door(held), tmp_path / "judge" / "balanced_replay_days.json"
    assert balanced_replay.main([str(tmp_path)], door=door, rates=RATES) == 0
    assert path.exists(), "the replay keeps no gain of any day"
    first = path.read_bytes()
    gains = json.loads(first)
    answer = json.loads((tmp_path / "judge" / "balanced_replay.json").read_bytes())
    since = date.fromisoformat(answer["first"])
    assert list(gains) == [day.isoformat() for day in DAYS if day > since]
    swing = stdev(gains.values()) * 252**0.5
    assert swing == pytest.approx(answer["yearly_swing_of_capital"], rel=0.01)
    path.unlink()
    assert balanced_replay.main([str(tmp_path)], door=door, rates=RATES) == 0
    assert path.read_bytes() == first, "an answer kept without them gets the same ones"
    held["VUAG"] = _bars(0.5)
    assert balanced_replay.main([str(tmp_path)], door=door, rates=RATES) == 1
    assert path.read_bytes() == first, "another run's gains are never written over them"
    #: all four stopped out at once: the days spent in cash are gains of nought, not days missing
    k = DAYS.index(date(2025, 6, 11))
    for symbol, swung in SWINGS.items():
        held[symbol] = [
            Bar(b.day, p, p, p, p, b.volume)
            for n, b in enumerate(_bars(swung))
            for p in [b.close * (1 if n < k else Decimal("0.85"))]
        ]
    assert balanced_replay.main([str(tmp_path / "all")], door=_door(held), rates=RATES) == 0
    cash = json.loads((tmp_path / "all/judge/balanced_replay_days.json").read_bytes())
    assert list(cash) == list(gains) and cash[DAYS[k + 1].isoformat()] == 0
