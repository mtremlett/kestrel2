"""A second big fall inside twelve months: the desk's own buys wait for his signature (RB-1162)."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from test_balanced import EVE, FOUR, IDS, OPEN, RATES, ROOM, SWINGS, _planted

from desk import balanced, book, day, day_parts, halt, venues
from desk.book_parts import add
from desk.broker import Pretend
from desk.halt import Blocker
from desk.lines import Line
from desk.orders import Charges
from desk.risk import Restart, restart_refused
from desk.store import Bar
from desk.trend import by_symbol

#: London's sessions of fourteen months, to the eve of the round
DAYS = [d for d in venues.sessions("LSE", date(2025, 11, 3), OPEN) if d < OPEN]
SECOND = DAYS[-21]  #: the later fall's one day, its twenty days served by OPEN
SIGNED = "fall_signed.txt"  #: his hand alone: one ISO date, the day he signs after a second fall


def _planted_up() -> dict[Line, list[Bar]]:
    """The four lines' bars, the index fund climbing so its last close is over its average."""
    prices = _planted()
    fund = next(line for line in prices if line.symbol == "VUAG")
    for n, b in enumerate(prices[fund][:-1]):  #: a steady climb, its last close over its average
        c = (b.close * (1 + Decimal(n) / 500)).quantize(Decimal("0.01"))
        prices[fund][n] = Bar(b.day, c, c, c, c, b.volume)
    prices[fund][-1] = Bar(OPEN, c, c, c, c, 10**7)
    return prices


def _bars() -> dict[Line, list[Bar]]:
    return {line: [b for b in bars if b.day < OPEN] for line, bars in _planted_up().items()}


def _round(root: Path, first: date, **files: str) -> tuple[Pretend, list[book.Sent]]:
    """The holding's round at OPEN by a book that fell past the limit on `first`, was back at its
    highest the session after, and fell again on SECOND, most of it won back the next day; the
    index fund over its average, the second fall's cause written, and his files as given."""
    root.mkdir()
    at = DAYS.index(first)
    pounds = dict.fromkeys(DAYS, 0) | {DAYS[at - 1]: 50_000, first: -40_000, DAYS[at + 1]: 45_000}
    pounds |= {SECOND: -40_000, DAYS[-20]: 30_000}
    free = Charges(*[Decimal(0)] * 5)
    rows = [
        day.Record(d, Decimal(p), free, Decimal(0), (), Decimal(0), 0) for d, p in pounds.items()
    ]
    assert add(root / day.RECORDS, day.HEADER, map(day_parts._row, rows))
    (root / day_parts.FALL_CAUSE).write_text(f"{SECOND} one bad week\n", "utf-8")
    for name, text in files.items():
        (root / f"{name}.txt").write_text(text, "utf-8")
    prices, saved = _planted_up(), _bars()
    broker, sent = Pretend(prices, {}), list[book.Sent]()
    for on in (EVE, OPEN):
        book.record_rates(root, on, RATES)
    broker.open(OPEN)
    balanced.trade(root, broker, (OPEN, None), saved, RATES, sent, ROOM)
    return broker, sent


def test_day_parts_hands_the_restart_rule_both_falls_and_his_signature(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for symbol, swing in zip(FOUR, (0.15, 0.2, 0.2, 0.25), strict=True):
        monkeypatch.setitem(SWINGS, symbol, swing)  #: no line past the one-market cap
    near, far = DAYS[-150], DAYS[5]  #: inside twelve months of the second fall, and over them
    eve, after = SECOND - timedelta(days=1), str(DAYS[DAYS.index(near) + 1])
    for what, first, files in (
        ("the first was over a year before", far, {}),
        ("he signed on the day", near, {"fall_signed": f"{SECOND}\n"}),
        ("he signed later", near, {"fall_signed": str(EVE)}),
    ):
        _, sent = _round(tmp_path / what, first, **files)
        assert [s.order_id for s in sent if s.filled] == list(IDS.values()), f"{what}: {sent}"
    #: his release, given after both, lifts the rule as before (its half size is another rule's)
    _, sent = _round(tmp_path / "released", near, fall_release=str(EVE))
    assert sent and not any("restart refused" in str(s.reason) for s in sent), sent
    lifted = day_parts.restart(tmp_path / "released", ROOM, OPEN, by_symbol(_bars(), {}))
    assert lifted is None, f"his release after both falls ends the rule: {lifted}"
    went = dict[str, tuple[str, ...]]()
    for what, files, words in (
        ("not signed", {}, "his signature"),
        ("signed for the first alone", {"fall_signed": str(eve)}, "his signature"),
        ("dated past today", {"fall_signed": "2027-01-05"}, "his signature"),
        ("not a date", {"fall_signed": "yes, go on\n"}, SIGNED),
    ):
        broker, sent = _round(root := tmp_path / what, near, **files)
        went[what] = broker.submitted()
        if not went[what]:
            listed = {b.order_id: b.reason for b in halt.morning(root, OPEN)[Blocker.GATE]}
            assert set(listed) == set(IDS.values()), f"{what}: {listed}"
            assert all(i in r and words in r for i, r in listed.items()), f"{what}: {listed}"
    assert went == dict.fromkeys(went, ()), "bought after a second big fall he has not signed"
    #: his release after the first lifts that fall's wait, and is no signature for the second: the
    #: rule is asked itself, for the holding's full size is refused at the gate after a release
    _round(root := tmp_path / "released between", near, fall_release=after)
    back = day_parts.restart(root, ROOM, OPEN, by_symbol(_bars(), {}))
    assert isinstance(back, Restart) and "his signature" in str(restart_refused(back)), back
    _a_long_fall(tmp_path / "long")


def _a_long_fall(root: Path) -> None:
    """A fall that lasted a month is dated by its last day when it is the earlier, and by its first
    when it is the later: never the further way, which could let it off."""
    root.mkdir()
    free, at = Charges(*[Decimal(0)] * 5), DAYS.index(SECOND)
    pounds = {DAYS[0]: 50_000, DAYS[1]: -40_000, DAYS[19]: -1, DAYS[30]: 45_000}
    pounds |= {DAYS[at - 9]: -40_000, SECOND: -1}
    rows = [
        day.Record(d, Decimal(p), free, Decimal(0), (), Decimal(0), 0)
        for d, p in (dict.fromkeys(DAYS, 0) | pounds | {DAYS[at + 1]: 30_000}).items()
    ]
    assert add(root / day.RECORDS, day.HEADER, map(day_parts._row, rows))
    back = day_parts.restart(root, ROOM, OPEN, by_symbol(_bars(), {}))
    assert isinstance(back, Restart) and back.falls == (DAYS[29], DAYS[at - 9]), back
