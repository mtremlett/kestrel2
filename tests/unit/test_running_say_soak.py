"""The intraday soak's day is told once after the close: its costs, stamp duty and what is held."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from test_running import MON, _desk

from desk import book, gateway, intraday, running
from desk.broker import Fill
from desk.lines import STAMP_DUTY
from desk.orders import pennies

READY = gateway.Known(gateway.State.READY, "ready")
FIRST, SECOND = sorted(intraday.ZOO_RULES)[:2]
DAILY = sorted(intraday.ZOO_DAILY)[0]
SOLD, KEPT, OTHER = "IITU", "VUSA", "ISF"
#: The soak's lines, the first two as shares that pay stamp duty (its lines today are all funds).
POOL = tuple(
    replace(ln, uk_tax=STAMP_DUTY) if ln.symbol in (SOLD, KEPT) else ln
    for ln in intraday.zoo_lines()
)


def _fill(name: str, symbol: str, shares: int, n: int) -> Fill:
    """One share dealt today by a machinery strategy, under its bar's order id."""
    side = "B" if shares > 0 else "S"
    oid = f"{MON:%Y%m%d}-{name}-{symbol}-{900 + n:04d}{side}"
    return Fill(f"soak{n}.01", oid, symbol, shares, Decimal(40), MON.date())


def _told(root: Path, fills: list[Fill], hours: tuple[int, ...], rated: bool = True) -> list[str]:
    """What the desk's message step says of the soak at each hour of a day with these fills."""
    desk, post = _desk(root)
    if rated:
        book.record_rates(root, MON.date(), {"GBP": Decimal(1)})
    if fills:
        book._record(root, fills)
    for hour in hours:
        running._say(desk, MON.replace(hour=hour, minute=0), READY)
    said = [str(c.args[0]) for c in post.call_args_list]
    return [s for s in said if "stamp duty" in s.lower()]


def test_the_soaks_costs_stamp_duty_and_unsold_line_are_told_once_after_the_close(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(intraday, "zoo_lines", lambda: POOL)
    trip = [_fill(FIRST, SOLD, 1, 1), _fill(FIRST, SOLD, -1, 2)]
    left = _fill(SECOND, KEPT, 1, 3)
    alone = tmp_path / "alone"
    _told(alone, [*trip, left], ())
    today = MON.date()
    _, costs = book.dealt(alone, POOL, today, today - timedelta(days=1), 0)
    assert costs.uk_taxes > 0  # both buys are of shares that pay it

    daily = _fill(DAILY, OTHER, 1, 4)  # a daily machinery trade: not the soak's
    words = _told(tmp_path / "left", [*trip, left, daily], (19, 21))
    assert len(words) == 1, f"the soak's day was told {len(words)} times, not once"
    (told,) = words
    assert f"£{pennies(costs.total)}" in told, told
    assert f"£{pennies(costs.uk_taxes)}" in told, told
    assert KEPT in told and SECOND in told and "flat" not in told.lower(), told
    assert OTHER not in told and "not evidence" in told.lower() and len(told) < 200, told

    (flat,) = _told(tmp_path / "flat", trip, (19,))
    assert "flat" in flat.lower(), flat
    assert not _told(tmp_path / "open", trip, (10,))  # its market still trades
    assert not _told(tmp_path / "none", [daily], (19,))  # no intraday soak trade that day
    gone = replace(_fill("flat", KEPT, -1, 5), execution_id="flat.01")
    (again,) = _told(tmp_path / "again", [left, gone, _fill(DAILY, KEPT, 1, 6)], (19,))
    assert "all flat" in again, again  # go flat sold the soak's share; the new one is not its
    (owed,) = _told(tmp_path / "owed", trip, (19,), rated=False)
    assert "not known" in owed and "nil" not in owed, owed
    many = [_fill(SECOND, ln.symbol, 1, n) for n, ln in enumerate(POOL[:12])]
    (full,) = _told(tmp_path / "many", many, (21,))
    assert "more held" in full and len(full) < 200, full


@pytest.mark.parametrize("name, desks", [("goflat", 0), ("zoo_goflat", 5)])
def test_go_flats_sale_of_a_soak_share_is_in_the_soaks_cost(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str, desks: int
) -> None:
    """Sold by go flat, alone on its line or beside shares of the desk's own that stay held."""
    monkeypatch.setattr(intraday, "zoo_lines", lambda: POOL)
    today, eve = MON.date(), MON.date() - timedelta(days=1)
    bought, gone = _fill(FIRST, KEPT, 1, 1), _fill(name, KEPT, -1, 2)
    others = [_fill("trend", KEPT, desks, 3)] if desks else []
    whole = {}
    for part, fills in {"both": [bought, gone], "sale": [replace(bought, day=eve), gone]}.items():
        _told(tmp_path / part, fills, ())
        whole[part] = book.dealt(tmp_path / part, POOL, today, eve, 0)[1].total
    assert whole["both"] > whole["sale"] > 0

    (told,) = _told(tmp_path / "told", [*others, bought, gone], (19,))
    assert f"cost £{pennies(whole['both'])}," in told and "all flat" in told, told
    held_over = [*others, replace(bought, day=eve), gone]  # bought the day before
    (later,) = _told(tmp_path / "later", held_over, (19,))
    assert f"cost £{pennies(whole['sale'])}," in later and "traded: 1;" in later, later
