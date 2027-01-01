"""A top-up of the four-line holding refused only because the sale that pays for it was put off is
owed on the days after, as that sale is (RB-1253)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
import test_balanced_first_day as first_day
from test_balanced import FOUR, RATES, ROOM
from test_balanced_first_day import EVE, FIRST, LINE, NEXT
from test_balanced_owed import THIRD, _morning

from desk import balanced, book, halt
from desk.halt import Blocker
from desk.orders import Order, Settings, stop_under
from desk.store import Bar

FOURTH = date(2027, 1, 7)
PAIR = ["VUAG", "SGLN"]


@pytest.mark.parametrize(
    ("full", "went"),
    [
        ((False, False, False, False), [PAIR, [], [], []]),
        ((True, False, False, False), [[], PAIR, [], []]),
        ((True, True, False, False), [[], [], PAIR, []]),
    ],
)
def test_a_top_up_whose_month_end_sale_was_carried_is_owed_until_the_sale_has_paid_for_it(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    full: tuple[bool, ...],
    went: list[list[str]],
) -> None:
    """All four lines held: VUAG 30% over its aim, SGLN under its own by the same pounds less two
    shares, so nothing is left to buy one share of it with until VUAG's sale has gone."""
    plain = first_day._prices()
    flat = {
        ln: [*s, *(Bar(on, *(s[-1].close,) * 4, 10**7) for on in (THIRD, FOURTH))]
        for ln, s in plain.items()
    }
    monkeypatch.setattr(first_day, "_prices", lambda: flat)
    desk, broker = first_day._begun(tmp_path / "desk", False)
    broker._faults.clear()
    saved = desk.held(FIRST)[0]
    aims = balanced._aims(desk.root, saved, RATES, (FIRST, EVE), ROOM, {}, every=True)
    assert isinstance(aims, dict), aims
    worth = {s: saved[LINE[s]][-1].close * RATES[LINE[s].currency] for s in FOUR}
    over = int(aims["VUAG"][0] * Decimal("0.3"))
    begun = {s: aims[s][0] for s in FOUR}
    begun["VUAG"] += over
    begun["SGLN"] -= int(over * worth["VUAG"] / worth["SGLN"]) - 2
    for symbol, shares in begun.items():
        line, at = LINE[symbol], saved[LINE[symbol]][-1].close
        name, fx = f"20261230-balanced-{symbol}", RATES[line.currency]
        order = Order(name, line, shares, at, fx, stop_under(line, at), session=EVE)
        assert book.send(desk.root, broker, order, Settings(ROOM.capital * 20)).filled == shares

    got, held = list[list[str]](), dict(begun)
    for on, spent in zip((FIRST, NEXT, THIRD, FOURTH), full, strict=True):
        got.append(_morning(desk, broker, on, spent))
        held = dict(book.positions(desk.root))
        cost = sum(held[s] * worth[s] for s in FOUR)
        assert cost <= sum(begun[s] * worth[s] for s in FOUR), f"{on}: bought with cash not there"
        if spent:
            listed = halt.morning(desk.root, on)[Blocker.CARRIED]
            said = {
                b.order_id.split("-")[2]: b.reason for b in listed if "-balanced-" in b.order_id
            }
            assert set(said) == set(PAIR), said
            assert "waits for the sale that pays for it" in said["SGLN"], said
    assert got == went, f"SGLN holds {held['SGLN']} of its aim of {aims['SGLN'][0]} shares"
    assert held["VUAG"] == aims["VUAG"][0], "sold down to its aim, no share twice"
    assert 0 <= aims["SGLN"][0] - held["SGLN"] <= 1, "bought up to its aim, to the whole share"
    assert all(held[s] == begun[s] for s in ("CMOD", "IDTL")), "a line at its aim is not traded"


@pytest.mark.parametrize(("put_off", "parked"), [(False, False), (True, False), (True, True)])
def test_a_top_up_with_no_cash_waits_only_for_a_sale_put_off_and_for_nothing_else(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, put_off: bool, parked: bool
) -> None:
    desk, broker = first_day._begun(tmp_path / "desk", False)
    line, saved = LINE["SGLN"], desk.held(FIRST)[0]
    at = saved[line][-1].close
    order = Order("20261230-balanced-SGLN", line, 5, at, Decimal(1), stop_under(line, at))
    assert book.send(desk.root, broker, order, ROOM).filled == 5
    if parked:
        no = ("SGLN: not sent, parked", Blocker.GATE)
        monkeypatch.setattr(balanced, "rule_refusal", lambda *_: no)
    aims, price = {"SGLN": (20, at * 20), "VUAG": (0, -at * 20)}, {"SGLN": at, "VUAG": at}
    priced, days = (line, saved[line], Decimal(1)), (EVE, FIRST)
    answer = balanced._top_up(desk.root, broker, priced, days, aims, price, ROOM, put_off)
    assert isinstance(answer, book.Sent) and answer.filled == 0, answer
    assert answer.blocker is (Blocker.CARRIED if put_off and not parked else Blocker.GATE), answer
    assert ("waits for the sale" in str(answer.reason)) is (put_off and not parked), answer
