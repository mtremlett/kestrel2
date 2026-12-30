"""Five of December's faults (2, 6, 9, 13, 17), each lived through the desk's own step."""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from test_rehearse_stalls import scripted
from test_running import BEFORE, DIP, ID, MON, VOLUME, _desk

from desk import book, clearance, paper, rehearse, trend, venues
from desk.lines import Line
from desk.store import Bar

ROUND = timedelta(minutes=5)
SCENES = {
    2: "test_two_stops_on_one_line_are_named_and_the_other_line_is_still_bought",
    6: "test_a_line_with_no_bar_is_named_and_a_read_that_times_out_costs_one_round",
    9: "test_an_order_tests_unbooked_shares_are_booked_once_over_three_mornings",
    13: "test_a_zoo_rule_with_no_fresh_bar_says_it_judged_none",
    17: "test_an_index_far_under_its_average_refuses_no_daily_buy_of_the_desks",
}


def test_two_stops_on_one_line_are_named_and_the_other_line_is_still_bought(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """4 Dec: two stops on one held line stopped every round."""
    desk, _ = _desk(tmp_path / "desk", IITU=DIP, AAPL=DIP, SMGB=DIP)
    scripted(monkeypatch, accepts=ID, fills=False)
    old, real = "20261112-rsi2_pullback-VUAG", paper.whole
    book._record(desk.root, [replace(BEFORE, order_id=old, symbol="VUAG")])

    def whole(door: paper.Door | None = None, seconds: float | None = None) -> paper.Account:
        found = real(door, seconds)
        stop = next(o for o in found.orders if o.kind.startswith("STP"))
        two = [
            replace(stop, broker_id=n, number=n, symbol="VUAG", ref=f"{old}-stop")
            for n in ("901", "902")
        ]
        held = replace(found.holdings[0], symbol="VUAG", currency="GBP", shares=Decimal(26))
        return replace(found, holdings=(*found.holdings, held), orders=(*found.orders, *two))

    monkeypatch.setattr(paper, "whole", whole)
    lived = rehearse.lived(desk, MON, MON + 2 * ROUND)
    told = "\n".join(lived.told)
    assert lived.faults == () and lived.sent == (ID,), "two stops cost the round or the other buy"
    assert "VUAG" in told and "those lines are parked" in told, told
    assert lived.booked["VUAG"] == 26


def test_a_line_with_no_bar_is_named_and_a_read_that_times_out_costs_one_round(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """7 and 8 Dec: no US bars were held, and reads timed out."""
    scripted(monkeypatch, accepts=ID, fills=False)
    bare, _ = _desk(tmp_path / "bare", IITU=DIP, AAPL=DIP[:-1], SMGB=DIP)
    opens = venues.hours("US", MON.date()).open + ROUND
    lived = rehearse.lived(bare, opens, opens + ROUND)
    told = [words for words in lived.told if words.startswith("New York, today's orders")]
    assert lived.faults == () and told and "no bar of Fri 13 Nov: AAPL" in told[0], lived.told

    slow, _ = _desk(tmp_path / "slow", IITU=DIP, AAPL=DIP, SMGB=DIP)
    asked, real = list[date](), slow.held

    def held(day: date) -> tuple[Mapping[Line, Sequence[Bar]], Collection[str]]:
        asked.append(day)
        if len(asked) == 1:
            raise TimeoutError("read timed out")
        return real(day)

    lived = rehearse.lived(replace(slow, held=held), MON, MON + 3 * ROUND)
    assert lived.lost == (MON,) and lived.sent == (ID,), "the next round did not trade"
    assert sum("read timed out" in words for words in lived.told) == 1, lived.told


def test_an_order_tests_unbooked_shares_are_booked_once_over_three_mornings(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """16 to 18 Dec: an order test's unbooked shares left three mornings not clean."""
    beside = tmp_path / clearance.BESIDE
    beside.mkdir()
    desk, _ = _desk(tmp_path / "desk", IITU=DIP, AAPL=DIP, SMGB=DIP)
    scripted(monkeypatch, accepts=ID, fills=False, orphan=("NVDA", 486))
    for at in (MON, MON + timedelta(days=1), MON + timedelta(days=2)):
        lived = rehearse.lived(desk, at, at + ROUND)
        check = clearance.checks(desk.root)[-1]
        assert lived.faults == () and "NVDA" not in lived.booked
        assert check.at.date() == at.date() and check.found is not None, check
        assert "NVDA" not in " ".join(check.found), "the morning is not clean"
        assert book.positions(beside) == {"NVDA": 486}, "booked again, or lost"


def test_a_zoo_rule_with_no_fresh_bar_says_it_judged_none(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """21 Dec: the zoo's rules judged nothing, with no fresh bar, and nobody was told."""
    desk, _ = _desk(tmp_path / "desk", IITU=DIP, AAPL=DIP, SMGB=DIP)
    scripted(monkeypatch, accepts=ID, fills=False)
    lived = rehearse.lived(replace(desk, zoo=True), MON, MON + 2 * ROUND)
    assert lived.faults == () and lived.sent == (ID,), "the zoo cost the desk its round"
    assert any("judged none of its" in words for words in lived.told), lived.told


def test_an_index_far_under_its_average_refuses_no_daily_buy_of_the_desks(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """18 Dec on: the index filter refused the five's buys, leaving days with no order."""
    days = venues.sessions("LSE", date(2025, 9, 1), date(2026, 11, 13))
    fall = [Bar(d, *(Decimal(400 - n),) * 4, VOLUME) for n, d in enumerate(days)]
    assert set(trend.INDEX.values()) == {"ISF", "SPY"}
    desk, _ = _desk(tmp_path / "desk", IITU=DIP, AAPL=DIP, SMGB=DIP, ISF=fall, SPY=fall)
    scripted(monkeypatch, accepts=ID, fills=False)
    lived = rehearse.lived(desk, MON, MON + ROUND)
    assert lived.faults == () and lived.sent == (ID,), "\n".join(lived.told)


def test_the_rehearsals_live_fifteen_of_decembers_eighteen_faults() -> None:
    """Each of the five is named beside its own scene, and the A-GATE's mark is met."""
    here = f"tests/unit/{Path(__file__).name}"
    named = {fault.number: fault.scene for fault in rehearse.DECEMBER if fault.scene}
    missing = [n for n, scene in SCENES.items() if named.get(n) != f"{here}::{scene}"]
    assert missing == [], f"faults with no rehearsal named: {missing}, {len(named)} of 18 lived"
    assert len(named) >= 15 and rehearse.main() == 0
