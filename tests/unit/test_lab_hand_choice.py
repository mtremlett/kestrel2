"""Tests for lab/hand_choice.py: one measured rule for each of his lines, on synthetic walks."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import timedelta
from pathlib import Path

from test_lab_rung import POUND, _walk, line_of

from desk import bars
from desk.command import POUND as DOLLAR_LINE
from lab import hand_choice, universe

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
    assert won.words.startswith("VUSA: breakout_20_10, the newest in-sample pick")
    assert "the walk's picks earned out of sample" in won.words
    picks = {w.rule: sum(len(v.gains) for v in won.walks if v.rule == w.rule) for w in won.walks}
    assert all(
        f"{rule} {n}" in won.words for rule, n in picks.items() if rule
    ), "each fold's own pick"
    lost = hand_choice.choose(ISF, TURNS, POUND, TURNS[-1].day, RULES)
    assert lost.walks[-1].rule == "breakout_20_10", "it still wins in-sample, on the old edge"
    assert lost.rule is None and lost.worst is not None and lost.worst.mean < 0
    assert lost.words.startswith("no rule earns its costs on ISF")


def test_an_epon_survivor_is_a_candidate_and_counted_a_trial() -> None:
    his = ("breakout_20_10", "bollinger_pullback")  #: the golden cross awaits its figure
    rules = hand_choice.candidates(his, his[1:])
    assert rules == (*his[1:], "breakout_20_10"), "his first, then EPON's, each once"
    assert hand_choice.candidates((), his[1:]) == his[1:], "no EPON rule: his alone"
    alone = hand_choice.choose(VUSA, EARNS, POUND, EARNS[-1].day, his[1:])
    tried = hand_choice.choose(VUSA, EARNS, POUND, EARNS[-1].day, rules)
    assert tried.tried == alone.tried + 1 and tried.rule == "breakout_20_10" != alone.rule
    owed = ("connors_double_7", "mansfield_rs_momentum")  #: a figure owed; ratio bars unserved
    more = hand_choice.choose(VUSA, EARNS, POUND, EARNS[-1].day, (*rules, *owed))
    assert (more.tried, more.rule) == (4, tried.rule), "each refused by name, a trial, none stops"
    assert [w.partition(":")[0] for w in more.refused] == list(owed)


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
    given = {VUSA: EARNS, ISF: short}
    words = hand_choice.write(
        out, (VUSA, ISF), given.__getitem__, POUND, EARNS[-1].day + timedelta(1), RULES
    )
    held = json.loads(out.read_text(encoding="utf-8"))
    assert held["code"] and held["run"] and held["end"] == str(EARNS[-1].day + timedelta(1))
    vusa, isf = held["lines"]
    assert vusa["line"] == "VUSA" and vusa["rule"] == "breakout_20_10" and vusa["data"]
    assert isf["line"] == "ISF" and isf["rule"] is None and "cannot be cut" in isf["refused"]
    assert "1 chosen" in words and "1 refused" in words


def test_a_line_missing_sessions_is_refused_by_the_ladders_preflight(tmp_path: Path) -> None:
    holed = (*EARNS[:700], *EARNS[760:])  #: sixty sessions gone from the middle
    hand_choice.write(
        tmp_path / "c.json", (VUSA,), {VUSA: holed}.__getitem__, POUND, holed[-1].day, RULES
    )
    (row,) = json.loads((tmp_path / "c.json").read_text(encoding="utf-8"))["lines"]
    assert row["rule"] is None and "refuses to start" in row["refused"]
    assert f"VUSA has no bar on {EARNS[700].day}" in row["refused"]


def test_an_unknown_rule_refuses_itself_alone_and_thin_evidence_is_said() -> None:
    made = hand_choice.choose(VUSA, EARNS, POUND, EARNS[-1].day, ("no_such_rule", *RULES))
    assert made.rule == "breakout_20_10" and made.tried == 3
    assert made.refused[0].startswith("no_such_rule:")
    few = hand_choice.choose(VUSA, EARNS[:700], POUND, EARNS[699].day, RULES)
    assert few.trades < hand_choice.FEW_TRADES and "thin:" in few.words
    assert ("not past luck" in few.words) is (few.corrected > 0.05)


def test_the_command_writes_a_row_for_every_line_of_his_list(tmp_path: Path) -> None:
    first = universe.WATCHLIST[0]
    with bars.writing(tmp_path / bars.LIVE) as opened:
        opened.days(first, [replace(b, day=b.day.replace(year=2026)) for b in EARNS[:3]])
        opened.days(DOLLAR_LINE, [replace(b, day=b.day.replace(year=2026)) for b in EARNS[:3]])
    assert hand_choice.main([str(tmp_path), str(tmp_path / "c.json")]) == 0
    rows = json.loads((tmp_path / "c.json").read_text(encoding="utf-8"))["lines"]
    assert [r["line"] for r in rows] == [line.symbol for line in universe.WATCHLIST]
    assert all(r["rule"] is None and r["refused"] for r in rows)
    assert "cannot be cut" in rows[0]["refused"]
    assert universe.WATCHLIST[1].symbol in rows[1]["refused"]
