"""Tests for lab/hand_choice.py: one hand rule a line, chosen in-sample and judged out of sample."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from test_lab_rung import POUND, _bars, _walk

from desk import bars
from desk.command import CAPITAL
from desk.lines import POUND as STERLING
from desk.orders import Settings
from desk.store import Bar
from lab import hand_choice, history_bars, ladder, universe
from lab.hand_signals import TREND_RULES
from lab.rung import Answer

EARNS, LOSES = universe.WATCHLIST[0], universe.WATCHLIST[2]  #: 3LGO and VUAG, both in pounds
#: a planted edge after each breakout, and a walk that loses after one
#: 1,500 days run 20 past the ladder's end, beyond which no pound rate is held
LATE = ladder.END + timedelta(20) - date(2010, 1, 1) - timedelta(1499)


def _late(series: tuple[Bar, ...]) -> tuple[Bar, ...]:
    return tuple(replace(bar, day=bar.day + LATE) for bar in series)


WALKS = {EARNS: _late(_walk(7, 0.012, days=1500)), LOSES: _late(_walk(7, -0.01, days=1500))}


def test_a_line_takes_its_in_sample_winner_and_a_losing_line_takes_none(tmp_path: Path) -> None:
    with bars.writing(tmp_path / bars.LIVE) as opened:
        for line, series in WALKS.items():
            opened.days(line, series)
        opened.days(STERLING, _late(_bars([1.25] * 1500)))
    hand_choice.main([str(tmp_path), str(tmp_path / "choice.txt")])
    written = (tmp_path / "choice.txt").read_text(encoding="utf-8").splitlines()
    settings, door = Settings(CAPITAL), history_bars.reader(tmp_path)  #: cut at ladder.END
    read = {ln: door(ln) for ln in WALKS}
    won, lost = (hand_choice.choose(ln, s, settings, POUND) for ln, s in read.items())
    newest = won.walked.folds[-1].inside.key.cell  #: the history the newest choice was made on
    held = read[EARNS]  #: as the store holds them, rounded on entry by the one writer
    seen = hand_choice.tried(EARNS, newest.start, newest.end, held, settings, POUND)
    assert won.rule == hand_choice.best(seen).key.cell.strategy == "breakout_20_10"
    assert won.mean is not None and won.mean > 0 and f"{won.mean * 100:.2f}%" in won.words
    assert lost.rule is None and f"no rule earns its costs on {LOSES.symbol}" in lost.words
    assert written[0].startswith("hand choice, run ") and won.words in written
    assert lost.words in written and f"{universe.WATCHLIST[1].symbol}: not judged" in written[2]
    #: a thin loser never outranks a well-tried earner that fell short of passing
    earner, loser = (
        replace(seen[0], answer=Answer.FAIL, t=Decimal("1.1")),
        replace(seen[1], answer=Answer.THIN, t=Decimal("-4.4")),
    )
    once = next(p for p in won.trades if p.gain > 0)  #: one trade, no t, earned after costs
    single = replace(seen[2], answer=Answer.THIN, t=None, trades=(once,))
    assert hand_choice.best([loser, earner, single]) is earner
    assert hand_choice.best([loser, replace(single, trades=()), single]) is single
    #: a rule whose trades earned after costs, its t below nothing, beats one trade's loss
    lost_once = next(p for v in seen for p in v.trades if p.gain < 0)
    earned = replace(earner, t=Decimal("-0.1"), trades=(once,))
    assert hand_choice.best([replace(single, trades=(lost_once,)), earned]) is earned
    assert [c.trials for c in won.luck] == [len(TREND_RULES)] * len(TREND_RULES)
    #: B3: the choice made at the newest fold's start is the same without any bar after it
    cut = [bar for bar in held if bar.day <= newest.end]
    blind = hand_choice.tried(EARNS, newest.start, newest.end, cut, settings, POUND)
    assert [(v.key, v.t, v.answer) for v in blind] == [(v.key, v.t, v.answer) for v in seen]
