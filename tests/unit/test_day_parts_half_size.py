"""When the restart rule itself lets buying begin again after a big fall, the desk's own buys are at
half size until sixty trading days have passed and the pot is up (RB-1134, his 22 December)."""

from __future__ import annotations

from dataclasses import astuple
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from test_balanced import FOUR, RATES, SWINGS, quiet
from test_balanced import ROOM as POT
from test_balanced_restart import _after_a_fall
from test_bar_rounds import _quoted  # noqa: F401 - its lines have a quoted spread
from test_bar_rounds_restart import _lived
from test_day_restart import CAUSE, FELL, HIGH, LATER, MINE, ROOM, SPY, UP, _bars, _kept

from desk import book, day, day_parts
from desk.broker import Fill, Pretend
from desk.orders import HOLDINGS
from desk.strategy import Action, Decision

BEGAN = date(2025, 10, 31)  #: the first morning the rule's twenty sessions are served
SIXTY = date(2026, 2, 18)  #: over sixty of London's sessions after it


def _bought(
    root: Path, on: date, *made: tuple[date, int], began: str = "", fall: int = -1_600
) -> int:
    """The shares one buy of the five got on a day, by a book that fell, won back 400 and made the
    rest as given, the index over its average and the cause written; began: the rule whose share
    was the first bought once the wait was served, sold since."""
    root.mkdir()
    _kept(root, (HIGH, 2_000), (FELL, fall), (UP, 400), *made)
    name = f"{BEGAN:%Y%m%d}-{began}-A"
    trip = [Fill(f"{name}{n}", name, "A", n, Decimal(1), BEGAN) for n in (1, -1)]
    book._write(root / book.LEDGER, [book.COLUMNS, *map(astuple, trip if began else [])])
    for when in (BEGAN, on):
        book.record_rates(root, when, {"GBP": Decimal(1)})
    quiet(root, on)
    (root / day_parts.FALL_CAUSE).write_text(CAUSE, "utf-8")
    whole = {MINE: _bars(on, 50, 0), SPY: _bars(on, 1_000, 1)}
    known = {line: tuple(b for b in bars if b.day < on) for line, bars in whole.items()}
    broker, sent = Pretend(whole, {}), list[book.Sent]()
    broker.open(on)
    wanted = [Decision("rsi2", "A", known[MINE][-1].day, Action.BUY)]
    rates = {"GBP": Decimal(1), "USD": Decimal("0.8")}
    day._orders(
        root, broker, ROOM, on, None, frozenset(), wanted, {"A": MINE}, known, rates, sent, None
    )
    (answer,) = sent
    assert answer.filled, answer.reason
    return answer.filled


def test_buying_the_restart_rule_lets_begin_again_is_at_half_size_until_sixty_days_and_a_higher_pot(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    whole = _bought(tmp_path / "never", LATER, fall=-1_400)
    up = (date(2025, 11, 5), 100)
    before = (date(2025, 10, 30), 100)  #: won while the desk waited: no gain since it began again
    five, four = "rsi2_pullback", "balanced"
    half = {
        "the first buy": _bought(tmp_path / "a", LATER),
        "however late the first buy": _bought(tmp_path / "b", SIXTY, up),
        "the days not passed": _bought(tmp_path / "c", LATER, up, began=five),
        "the pot no higher": _bought(tmp_path / "d", SIXTY, before, began=five),
        "begun by a stranger": _bought(tmp_path / "e", SIXTY, up, began="stranger"),
    }
    wrong = {what: n for what, n in half.items() if not 0 < n <= whole // 2}
    assert not wrong, f"over half of {whole} shares after a big fall: {wrong}"
    for began in (five, four):  #: sixty days on and the pot up: the whole again
        assert _bought(tmp_path / f"full {began}", SIXTY, up, began=began) == whole

    for symbol, swing in zip(FOUR, (0.15, 0.2, 0.2, 0.25), strict=True):
        monkeypatch.setitem(SWINGS, symbol, swing)
    _, sent = _after_a_fall(tmp_path / "holding", 20, "{fell} one bad week\n")
    assert [s.filled > 0 for s in sent] == [True] * 4, f"the holding's own buys all go: {sent}"
    room = POT.capital / HOLDINGS / 2
    spent = {
        f.symbol: f.quantity * f.price * RATES["USD" if f.symbol in ("CMOD", "IDTL") else "GBP"]
        for f in book.fills(tmp_path / "holding")
    }
    assert all(p <= room * Decimal("1.001") for p in spent.values()), f"over {room}: {spent}"

    shares = dict[str, int]()
    for what, waited in (("quiet", None), ("fallen", 20)):  #: a five-minute rule's buy
        _lived(tmp_path / what, waited, "flip", monkeypatch)
        shares[what] = book.fills(tmp_path / what)[0].quantity
    assert 0 < shares["fallen"] <= shares["quiet"] // 2, f"a five-minute buy: {shares}"


def test_an_older_release_still_halves_a_buy_a_later_fall_asks_nothing_more_of(
    tmp_path: Path,
) -> None:
    """The pot is over where the rule began again, and under where his release did."""
    root = tmp_path / "older"
    up = (date(2025, 11, 5), 100)
    _bought(root, SIXTY, up, began="rsi2_pullback")
    _kept(root, (HIGH, 0), (FELL, -1_600), (UP, 400), up)

    def part() -> Decimal:
        return day_parts.part_of_room(day.standing(root, SIXTY, room=ROOM).resumed)

    assert part() == 1
    (root / day_parts.FALL_RELEASE).write_text(f"{HIGH}\n", "utf-8")
    assert part() == Decimal("0.5")
