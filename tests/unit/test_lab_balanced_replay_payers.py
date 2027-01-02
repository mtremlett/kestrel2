"""The holding's replay keeps nothing while a fund that pays out has no dividends-in history."""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from dataclasses import replace
from pathlib import Path

import pytest
from test_lab_balanced_replay import RATES, SWINGS, _bars

from desk.lines import TAG, TRADED, Line
from desk.store import Bar
from lab import balanced_replay, universe

LINES = {line.symbol: line for line in TRADED if line.symbol in SWINGS}


def _lacking(*symbols: str) -> Callable[[Line], Sequence[Bar]]:
    """The history's door on made-up bars, with no dividends-in history of `symbols`."""
    held = {symbol: _bars(swing) for symbol, swing in SWINGS.items()}

    def door(line: Line) -> Sequence[Bar]:
        if line.adjusted and line.symbol.removesuffix(TAG) in symbols:
            raise ValueError(f"{line.symbol} is not held")
        return held[line.symbol.removesuffix(TAG)]

    return door


def test_nothing_is_kept_while_a_paying_line_has_no_dividends_in_history(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    #: a line that pays nothing is replayed on its traded prices and named, as it always was
    plain = tmp_path / "plain"
    assert balanced_replay.main([str(plain)], door=_lacking("CMOD"), rates=RATES) == 0
    kept = json.loads((plain / "judge" / "balanced_replay.json").read_bytes())
    assert kept["dividends_missing"] == ["CMOD"]

    #: the long US government bond fund pays out: at true costs and at twice, refused by name
    refused = tmp_path / "refused"
    for costs in ([], ["2"]):
        with pytest.raises(ValueError, match="IDTL.*dividends"):
            balanced_replay.main([str(refused), *costs], door=_lacking("IDTL", "CMOD"), rates=RATES)
        assert not list(refused.rglob("*.json")), "a refused replay keeps no file"

    #: who pays is the research list's own word, asked each run, never a name the replay knows
    twin = replace(LINES["CMOD"], symbol=f"CMOD{TAG}", adjusted=True)
    monkeypatch.setattr(universe, "LONDON_ADJUSTED", (twin,))
    with pytest.raises(ValueError, match="CMOD.*dividends"):
        balanced_replay.main([str(refused)], door=_lacking("CMOD"), rates=RATES)
    assert not list(refused.rglob("*.json")), "a refused replay keeps no file"
    told = tmp_path / "told"
    assert balanced_replay.main([str(told)], door=_lacking("IDTL"), rates=RATES) == 0
