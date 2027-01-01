"""The four-line holding's first day and its next morning, lived through London's own round on the
pretend broker with the switch in place: a part fill, the stops, the morning's check, and a share
of another fund on the same index standing in the way of its own (NORTH_STAR G3)."""

from __future__ import annotations

import random
from collections.abc import Mapping
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from test_balanced import FOUR, RATES, ROOM, quiet
from test_running import _desk

from desk import balanced, book, halt, rounds, venues
from desk.broker import Fault, Pretend
from desk.halt import Blocker
from desk.lines import TRADED, Line
from desk.orders import Order, Sale, stop_under
from desk.running_notes import Desk
from desk.store import Bar

EVE, FIRST, NEXT = date(2026, 12, 31), date(2027, 1, 4), date(2027, 1, 5)
SWINGS = {"VUAG": 0.15, "SGLN": 0.2, "CMOD": 0.2, "IDTL": 0.25}
LINE = {ln.symbol: ln for ln in TRADED if ln.symbol in (*FOUR, "VUSA")}


def _prices() -> dict[Line, list[Bar]]:
    """Each line's own seeded walk to the year's last close, flat after it; VUSA moves as VUAG."""

    def bars(closes: Mapping[date, float]) -> list[Bar]:
        out = [(on, Decimal(str(round(p, 2)))) for on, p in closes.items()]
        out += [(on, out[-1][1]) for on in (FIRST, NEXT)]
        up, down = Decimal("1.005"), Decimal("0.995")
        return [Bar(on, p, p * up, p * down, p, 10**7) for on, p in out]

    walks = dict[str, dict[date, float]]()
    for seed, (symbol, swing) in enumerate(SWINGS.items()):
        draw, price = random.Random(seed), 100.0  # noqa: S311 - planted prices
        walks[symbol] = {
            on: (price := price * (1 + draw.gauss(0, swing / 252**0.5)))
            for on in venues.sessions("LSE", date(2025, 10, 1), EVE)
        }
    walks["VUSA"] = {on: p * 0.8 for on, p in walks["VUAG"].items()}
    return {LINE[s]: bars(closes) for s, closes in walks.items()}


def _begun(root: Path, share: bool) -> tuple[Desk, Pretend]:
    """The desk on the eve, its switch placed, with one share of VUSA held or with nothing; the
    broker fills CMOD's first buy in part."""
    prices = _prices()
    broker = Pretend(prices, {"CMOD": Fault.PARTIAL})
    made = _desk(root)[0]
    desk = Desk(
        made.root,
        ROOM,
        made.post,
        lambda _: RATES,
        made.hot,
        lambda today: ({ln: [b for b in s if b.day < today] for ln, s in prices.items()}, set()),
        made.door,
    )
    (root / balanced.BALANCED_SWITCH).write_text(" ".join(FOUR) + "\n", encoding="utf-8")
    book.record_rates(root, EVE, RATES)
    broker.open(EVE)
    if share:
        line = LINE["VUSA"]
        price = next(b.close for b in prices[line] if b.day == EVE)
        name = f"{EVE:%Y%m%d}-rsi2_pullback-VUSA"
        order = Order(name, line, 1, price, Decimal(1), stop_under(line, price), session=EVE)
        assert book.send(root, broker, order, ROOM).filled == 1
    return desk, broker


def _round(desk: Desk, broker: Pretend, on: date) -> tuple[str, ...]:
    """London's first round of the day: the orders it gave the broker."""
    quiet(desk.root, on)
    before = len(broker.submitted())
    now = datetime(on.year, on.month, on.day, 8, 5, tzinfo=UTC)
    rounds._round(desk, broker, "LSE", now)  # type: ignore[arg-type] # the pretend broker
    return broker.submitted()[before:]


@pytest.mark.parametrize("share", [False, True])
def test_the_four_lines_first_day_and_next_morning_hold_with_a_part_fill_and_a_same_index_share(
    tmp_path: Path, share: bool
) -> None:
    root = tmp_path / "desk"
    desk, broker = _begun(root, share)
    saved = desk.held(FIRST)[0]
    aims = balanced._aims(root, saved, RATES, (FIRST, EVE), ROOM, {})
    assert isinstance(aims, dict), aims
    broker.open(FIRST)

    bought = [s for s in FOUR if not (share and s == "VUAG")]
    assert _round(desk, broker, FIRST) == tuple(f"{EVE:%Y%m%d}-balanced-{s}" for s in bought)
    held = book.positions(root)
    want = {s: aims[s][0] for s in bought}
    assert all(0 <= want[s] - held[s] <= 1 for s in bought if s != "CMOD"), (held, want)
    assert 0 < held["CMOD"] <= want["CMOD"] // 2, "CMOD came in part"
    assert set(held) == {*bought, *(["VUSA"] if share else [])}
    assert dict(broker.stops()) == held, "each line's stop rests for the shares that came"
    listed = {b.order_id: (k, b.reason) for k, v in halt.morning(root, FIRST).items() for b in v}
    refused = listed.get(f"{EVE:%Y%m%d}-balanced-VUAG")
    if share:
        assert refused and refused[0] is Blocker.GATE
        assert "with held VUSA, above the cap of 0.90" in str(refused[1])
    else:
        assert refused is None

    assert _round(desk, broker, FIRST) == (), "a second pass that day buys no more of any"
    assert book.positions(root) == held

    broker.open(NEXT)  #: the next morning's check, before any order
    assert book.reckon(root, broker, NEXT)[:2] == (held, ())
    if share:
        sale = Sale(f"{FIRST:%Y%m%d}-rsi2_pullback-VUSA", LINE["VUSA"], 1, session=FIRST)
        assert book.send(root, broker, sale, ROOM).filled == 1
    missing = (f"{FIRST:%Y%m%d}-balanced-VUAG",) if share else ()
    assert _round(desk, broker, NEXT) == missing, "the missing line alone is bought"
    now = book.positions(root)
    assert set(now) == set(FOUR) and {s: now[s] for s in bought} == {s: held[s] for s in bought}
    assert book.reckon(root, broker, NEXT)[:2] == (now, ())
