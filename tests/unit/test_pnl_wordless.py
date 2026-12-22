"""His hourly profit line names each of the desk's own orders of today that ended unfilled with
none of the broker's words kept, so a stall of the desk's own nobody can explain reaches him."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from pathlib import Path

from test_pnl import EQQQ, NOW, _desk

from desk import bars, keeper, order_times, paper, pnl


def test_his_hourly_names_the_desks_own_orders_of_today_that_ended_unfilled_with_no_words_kept(
    tmp_path: Path,
) -> None:
    """21 Dec 2026: a sale was accepted and never filled and nothing kept said why. The order
    tests' hourly line names such an order of theirs; the desk's own went unsaid. Of the desk's
    orders of today only the one unfilled with no words kept is named: a filled one, one whose
    words are kept and an earlier day's are not, and an hour with none reads as it does now."""
    daily = _desk(tmp_path, kept=2300)
    with bars.writing(tmp_path / keeper.HOT) as round_:
        round_.five(EQQQ, [])

    def said() -> str:
        return pnl.told(tmp_path, tmp_path / keeper.HOT, daily, {}, Decimal(1000), NOW)

    plain = said()
    minute = timedelta(minutes=1)
    for order_id, at, events, words in (
        ("stalled-VUSA", NOW - 15 * minute, ("sent", "cancelled"), ()),
        ("explained-VUSA", NOW - 7 * minute, ("sent", "cancelled"), ("Cancelled",)),
        ("earlier-VUSA", NOW - timedelta(days=3), ("sent", "cancelled"), ()),
        ("filled-ISF", NOW - 10 * minute, ("sent", "fill"), ()),
    ):
        stamps = iter(at + timedelta(seconds=s) for s in range(9))
        times = order_times.Times(stamps.__next__, paper.DESK)
        for event in events:
            times.note(event, "5" if event == "fill" else "")
        times.words.update({word: at.isoformat() for word in words})
        times.keep(tmp_path, order_id)

    text = said()
    assert "stalled-VUSA" in text, f"the desk's own unexplained stall of today went unsaid: {text}"
    assert text.startswith(plain), f"the hour's own figures changed: {text}"
    for accounted in ("explained-VUSA", "earlier-VUSA", "filled-ISF"):
        assert accounted not in text, f"an order accounted for, or another day's, named: {text}"
    (tmp_path / order_times.TIMES).unlink()
    (tmp_path / order_times.WORDS).unlink()
    assert said() == plain, "an hour with no order kept reads as now"
