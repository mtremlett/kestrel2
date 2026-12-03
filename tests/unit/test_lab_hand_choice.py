"""Tests for lab/hand_choice.py: one measured rule for each of his lines, on synthetic walks."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import timedelta
from pathlib import Path

from test_lab_rung import POUND, _walk, line_of

from lab import hand_choice

VUSA, ISF = line_of("VUSA"), line_of("ISF")  #: two pound lines: no rate is read
RULES = ("breakout_20_10", "trend_50_200")
#: a planted edge after each breakout; and one that turns to a planted loss halfway
EARNS, TURNS = _walk(7, 0.012, days=1500), _walk(7, 0.012, -0.012, days=750)


def test_a_line_takes_its_in_sample_winner_and_a_losing_line_takes_none() -> None:
    won = hand_choice.choose(VUSA, EARNS, POUND, EARNS[-1].day, RULES)
    assert won.rule == "breakout_20_10" and won.tried == len(RULES)
    assert all(walk.rule == won.rule for walk in won.walks), "each fold's in-sample winner"
    assert won.trades > 0 and won.mean > 0, "it earned out of sample after costs"
    assert won.worst in won.walks and 0 < won.corrected <= 1
    assert "breakout_20_10" in won.words and "out of sample" in won.words
    lost = hand_choice.choose(ISF, TURNS, POUND, TURNS[-1].day, RULES)
    assert lost.walks[-1].rule == "breakout_20_10", "it still wins in-sample, on the old edge"
    assert lost.rule is None and lost.worst is not None and lost.worst.mean < 0
    assert lost.words.startswith("no rule earns its costs on ISF")


def test_the_choice_at_a_day_never_reads_a_later_bar() -> None:
    end = EARNS[1200].day
    seen = hand_choice.choose(VUSA, EARNS[:1201], POUND, end, RULES)
    tripled = {f: 3 for f in ("open", "high", "low", "close")}
    later = [replace(b, **{f: getattr(b, f) * k for f, k in tripled.items()}) for b in EARNS[1201:]]
    assert hand_choice.choose(VUSA, (*EARNS[:1201], *later), POUND, end, RULES) == seen
    assert hand_choice.choose(VUSA, EARNS, POUND, end, RULES) == seen


def test_the_file_names_each_line_its_versions_and_a_refused_line(tmp_path: Path) -> None:
    short = EARNS[:3]  #: too few bars to cut into folds: named, never stopping the rest
    out = tmp_path / "choice.json"
    words = hand_choice.write(
        out, {VUSA: EARNS, ISF: short}, POUND, EARNS[-1].day + timedelta(1), RULES
    )
    held = json.loads(out.read_text(encoding="utf-8"))
    assert held["code"] and held["run"] and held["end"] == str(EARNS[-1].day + timedelta(1))
    vusa, isf = held["lines"]
    assert vusa["line"] == "VUSA" and vusa["rule"] == "breakout_20_10" and vusa["data"]
    assert isf["line"] == "ISF" and isf["rule"] is None and "cannot be cut" in isf["refused"]
    assert "1 chosen" in words and "1 refused" in words
