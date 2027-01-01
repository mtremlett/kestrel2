"""After his release of a big fall the holding buys half its aim, in the gate's part (RB-1287)."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import pytest
import test_balanced_first_day as first_day
from test_balanced import FOUR, RATES, ROOM, quiet
from test_balanced_first_day import EVE, FIRST, LINE

from desk import balanced, book, day, day_parts, halt, rounds, venues
from desk.book_parts import add
from desk.broker import Pretend
from desk.halt import Blocker
from desk.orders import HOLDINGS, Charges, Order, Settings, stop_under
from desk.running_notes import Desk

GATE = ROOM.capital / HOLDINGS / 2  #: the most of one line the gate lets be held at half size


def _lived(root: Path, freed: int | None, won: int = 0, **owns: str) -> tuple[Desk, Pretend]:
    """London's first round of the month by a book that fell past the limit, his release given that
    many of London's sessions before (None: no fall) and the pot so much up since; owns: the lines
    the holding has, each as a part of its whole aim."""
    desk, broker = first_day._begun(root, False)
    broker._faults.clear()
    days = [d for d in venues.sessions("LSE", date(2026, 7, 1), FIRST) if d < FIRST]
    if freed is not None:
        pounds = {days[-freed - 2]: -40_000, days[-freed]: won}
        free = Charges(*[Decimal(0)] * 5)
        rows = [
            day.Record(d, Decimal(p), free, Decimal(0), (), Decimal(0), 0)
            for d, p in pounds.items()
        ]
        assert add(root / day.RECORDS, day.HEADER, map(day_parts._row, rows))
        (root / day_parts.FALL_RELEASE).write_text(f"{days[-freed]}\n", "utf-8")
    saved = desk.held(FIRST)[0]
    for symbol, part in owns.items():
        line, shares = LINE[symbol], int(_aims(desk)[symbol] * Decimal(part))
        at, fx = saved[line][-1].close, RATES[line.currency]
        name = f"20261230-balanced-{symbol}"
        order = Order(name, line, shares, at, fx, stop_under(line, at), session=EVE)
        assert book.send(root, broker, order, Settings(ROOM.capital * 20)).filled == shares
    quiet(root, FIRST)
    broker.open(FIRST)
    now = datetime(FIRST.year, FIRST.month, FIRST.day, 8, 5, tzinfo=UTC)
    rounds._round(desk, broker, "LSE", now)  # type: ignore[arg-type] # the pretend broker
    return desk, broker


def _aims(desk: Desk) -> dict[str, int]:
    """The whole shares the holding aims at of each line, the fall apart."""
    saved = desk.held(FIRST)[0]
    aims = balanced._aims(desk.root, saved, RATES, (FIRST, EVE), ROOM, {}, every=True)
    assert isinstance(aims, dict), aims
    return {s: n for s, (n, _) in aims.items()}


def _pounds(desk: Desk) -> dict[str, Decimal]:
    saved, held = desk.held(FIRST)[0], book.positions(desk.root)
    return {s: n * saved[LINE[s]][-1].close * RATES[LINE[s].currency] for s, n in held.items()}


def test_after_his_release_the_holding_buys_half_its_aim_and_no_more_than_the_gate_allows(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for symbol, swing in zip(FOUR, (0.1, 0.25, 0.2, 0.2), strict=True):
        monkeypatch.setitem(first_day.SWINGS, symbol, swing)  #: one far over a fifth, one under
    plain, _ = _lived(tmp_path / "never", None)
    whole, aims = book.positions(plain.root), _aims(_lived(tmp_path / "x", None)[0])
    assert set(whole) == set(FOUR), halt.morning(plain.root, FIRST)
    pounds = _pounds(plain)
    assert min(pounds.values()) / 2 < GATE < max(pounds.values()) / 2, f"both bounds met: {pounds}"

    for what, freed, won in (("fresh", 1, 0), ("no higher", 70, 0), ("too soon", 30, 5_000)):
        desk, broker = _lived(tmp_path / what, freed, won)
        held = book.positions(desk.root)
        gate = halt.morning(desk.root, FIRST).get(Blocker.GATE, ())
        said = [b.reason for b in gate if "-balanced-" in b.order_id]
        assert set(held) == set(FOUR), f"{what}: he released and the holding bought {held}: {said}"
        assert dict(broker.stops()) == held
        for symbol, spent in _pounds(desk).items():
            half = min(pounds[symbol] / 2, GATE)
            assert half * Decimal("0.99") < spent <= half * Decimal("1.001"), f"{what}, {symbol}"

    line, bars = LINE["SGLN"], desk.held(FIRST)[0][LINE["SGLN"]]
    for asked, shares in ((100, 50), (30, 30)):  #: a whole aim of 100 shares, or the cash for 30
        aim = (asked, 100 * bars[-1].close)
        got = balanced._after_fall(desk.root, (line, bars, Decimal(1), aim), FIRST, ROOM)
        assert got == (shares, 50 * bars[-1].close), "half the whole aim, never half the cash there"
    one = (line, bars, Decimal(1), (1, bars[-1].close * Decimal("1.5")))
    answer = balanced._sized(desk.root, one, (EVE, FIRST), {}, ROOM)
    assert isinstance(answer, book.Sent) and answer.blocker is Blocker.GATE
    assert "half size after a big fall buys no whole share" in str(answer.reason)

    desk, _ = _lived(tmp_path / "served", 70, 5_000)
    later = _pounds(desk)
    assert set(later) == set(FOUR), f"sixty days on and the pot up: {later}"
    for symbol, now in later.items():  #: the gate's own part of a line is then its whole fifth
        most = min(pounds[symbol], GATE * 2)
        assert most * Decimal("0.99") < now <= most * Decimal("1.001"), f"served, {symbol}"

    desk, _ = _lived(tmp_path / "over", 1, VUAG="1.3", SGLN="1", CMOD="1", IDTL="0.2")
    held = book.positions(desk.root)
    assert abs(held["VUAG"] - aims["VUAG"]) <= 1, "a sale goes to the whole aim, never further"
    assert (held["SGLN"], held["CMOD"]) == (aims["SGLN"], aims["CMOD"]), "what is held is kept"
    top = _pounds(desk)["IDTL"]
    assert GATE * Decimal("0.9") < top <= GATE, f"a top-up is held to the half too: {top}"
