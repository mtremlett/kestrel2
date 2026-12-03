"""Hand signals, the levels (rungs-hand-levels): a rule's buy on the newest bar names its entry,
its stop two ATRs under and three targets a risk apart; a later bar tells each level it first
reaches, once; no event of an older bar is said."""

from __future__ import annotations

from decimal import Decimal

from test_lab_rung import _bars

from lab import hand_signals as hand
from lab.hand_signals import Kind

#: 25 flat days at 10 (ATR 0.1), a breakout close of 11, a day back at 11, then a close of 11.7
#: whose high (11.7585) passes TP2 (11.60) and not TP3 (11.90), then the same day again
LINE = _bars([10.0] * 25 + [11.0, 11.0, 11.7, 11.7])
BUY_BAR = 26  #: the bars up to and with the breakout close


def _said(upto: int) -> list[hand.Event]:
    return [e for e in hand.events("NVDA", LINE[:upto]) if e.rule == "breakout_20_10"]


def test_a_buy_names_its_stop_and_three_targets_by_its_atr() -> None:
    (buy,) = _said(BUY_BAR)
    #: ATR = (19 x 0.1 + 1.105) / 20 = 0.15025; stop 11 - 0.3005; R 0.3005
    assert (buy.kind, buy.day, buy.levels.entry, buy.levels.stop) == (
        Kind.BUY,
        LINE[25].day,
        Decimal("11.00"),
        Decimal("10.70"),
    )
    assert buy.levels.targets == (Decimal("11.30"), Decimal("11.60"), Decimal("11.90"))
    assert buy.name == f"hand NVDA breakout_20_10 {LINE[25].day} BUY"
    for word in ("breakout_20_10", "daily", "11.00", "10.70", "11.30", "11.60", "11.90"):
        assert word in buy.words
    assert buy.words.endswith("machinery, unjudged: not advice")
    assert _said(BUY_BAR + 1) == [], "the buy is never said again, nor a quiet day"
    tp1, tp2 = _said(BUY_BAR + 2)
    assert [(e.kind, e.day, e.entry_day) for e in (tp1, tp2)] == [
        (Kind.TP1, LINE[27].day, LINE[25].day),
        (Kind.TP2, LINE[27].day, LINE[25].day),
    ]
    assert tp2.name == f"hand NVDA breakout_20_10 {LINE[25].day} TP2"
    assert _said(BUY_BAR + 3) == [], "a target reached before is never said again"


def test_a_stop_or_the_rules_exit_ends_the_trade_once() -> None:
    fall = _bars([10.0] * 25 + [11.0, 10.6, 9.0])  #: 10.6's low (10.547) passes the stop
    kinds = [
        [e.kind for e in hand.events("NVDA", fall[:n]) if e.rule == "breakout_20_10"]
        for n in (27, 28)
    ]
    assert kinds == [[Kind.STOP], []], "the exit after a stop is not said: the trade is over"
    calm = _bars([10.0] * 25 + [11.0] * 12 + [10.9])  #: under ten days' lows, over the stop
    (sell,) = [e for e in hand.events("NVDA", calm) if e.rule == "breakout_20_10"]
    assert (sell.kind, sell.entry_day, sell.day) == (Kind.SELL, calm[25].day, calm[-1].day)
    assert {e.rule for e in hand.events("NVDA", LINE)} <= set(hand.HIS_RULES)
