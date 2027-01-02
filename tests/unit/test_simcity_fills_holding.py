"""The fills replay decides the four-line holding's buys again by the holding's own rule, and its
last line says how many of the buys it judged."""

from __future__ import annotations

import csv
import random
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from desk import balanced, book, command, keeper, orders, simcity_fills, venues
from desk.broker import Fill, Pretend
from desk.lines import Line
from desk.orders import REAL_MONEY_LINES, Settings
from desk.store import Bar

OPEN, EVE = date(2027, 1, 4), date(2026, 12, 31)  #: the holding's first session, the one before
RATES = {"GBP": Decimal(1), "USD": Decimal("0.8")}
ROOM = Settings(command.CAPITAL, lines=REAL_MONEY_LINES)
SWINGS = {"VUAG": 0.15, "SGLN": 0.2, "CMOD": 0.2, "IDTL": 0.25}


def _prices() -> dict[Line, list[Bar]]:
    """Each line's own seeded walk to the year's last close, and an opening day at that close."""
    out = dict[Line, list[Bar]]()
    for n, line in enumerate(balanced.BALANCED_LINES):
        draw, price, bars = random.Random(n), 100.0, list[Bar]()  # noqa: S311 - planted prices
        for on in venues.sessions("LSE", date(2025, 10, 1), EVE):
            price *= 1 + draw.gauss(0, SWINGS[line.symbol] / 252**0.5)
            p = Decimal(str(round(price, 2)))
            bars.append(Bar(on, p, p, p, p, 10**7))
        p = bars[-1].close
        out[line] = [*bars, Bar(OPEN, p, p, p, p, 10**7)]
    return out


def _first_morning(root: Path) -> dict[Line, list[Bar]]:
    """The four lines bought once by the desk's own code at the pretend broker; the bars kept."""
    root.mkdir()
    prices = _prices()
    saved = {line: [b for b in bars if b.day < OPEN] for line, bars in prices.items()}
    broker = Pretend(prices, {})
    book.record_rates(root, OPEN, RATES)
    broker.open(OPEN)
    sent = list[book.Sent]()
    balanced.trade(root, broker, (OPEN, None), saved, RATES, sent, ROOM)
    assert [s.blocker for s in sent] == [None] * 4, sent
    return saved


def test_the_holdings_buys_are_judged_by_its_own_rule_and_the_last_line_counts_them(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / command.ROOT
    saved = _first_morning(root)
    monkeypatch.setattr(keeper, "saved", lambda *_: (saved, frozenset()))
    monkeypatch.setattr(command, "rates", lambda *_: RATES)
    monkeypatch.setattr(simcity_fills, "SCHEDULES", {date.min: orders.FEES})
    env = {"KESTREL2_DATA": str(tmp_path)}

    code = simcity_fills.main(env)
    said = capsys.readouterr().out
    assert code == 0, said  #: the desk's own four buys, decided again, come out the same
    assert "4 of 4 buys judged" in said.splitlines()[-1], said

    ledger = root / "ledger.csv"
    with ledger.open(newline="", encoding="utf-8") as kept:
        rows = list(csv.reader(kept))
    for i in range(1, 5):  #: each line's shares in turn, a twentieth more than the rule gives
        wrong = [list(r) for r in rows]
        wrong[i][3] = str(int(rows[i][3]) * 21 // 20)
        with ledger.open("w", newline="", encoding="utf-8") as write:
            csv.writer(write).writerows(wrong)
        code = simcity_fills.main(env)
        last = capsys.readouterr().out.splitlines()[-1]
        assert code == 1, f"{rows[i][2]}: shares the rule never gave were passed"
        assert last.startswith(f"fill {rows[i][0]}: size recorded {wrong[i][3]}, replayed "), last


def _bought(symbol: str, eve: date, day: date, n: int, price: Decimal, part: str) -> Fill:
    return Fill(part, f"{eve:%Y%m%d}-balanced-{symbol}", symbol, n, price, day)


def test_a_holding_buy_filled_in_parts_is_whole_and_a_held_line_is_bought_again_only_at_a_reset(
    tmp_path: Path,
) -> None:
    saved = _first_morning(tmp_path / "desk")
    fills = list(book.fills(tmp_path / "desk"))

    def told(ledger: list[Fill]) -> list[tuple[str, str]]:
        found = simcity_fills.replay(lambda *_: (), saved, ledger, {}, ROOM, RATES)
        return [(m.fill, m.field) for m in found]

    first = fills[0]
    halves = [
        _bought(first.symbol, EVE, OPEN, n, first.price, part)
        for part, n in (("a", 100), ("b", first.quantity - 100))
    ]
    assert told([*halves, *fills[1:]]) == []
    short = [halves[0], replace(halves[1], quantity=50), *fills[1:]]
    assert told(short) == [("b", "size")], "a buy left short was passed, or told at each part"

    again = date(2027, 1, 5)
    for line, bars in saved.items():
        p = bars[-1].close
        bars.append(Bar(OPEN, p, p, p, p, 10**7))
        assert line.symbol in {f.symbol for f in fills}
    more = _bought(first.symbol, OPEN, again, 500, first.price, "again")
    assert told([halves[0], *fills[1:], more])[-1] == (
        "again",
        "rule",
    ), "a held line bought again was passed"

    half = [
        _bought(f.symbol, date(2026, 12, 30), EVE, f.quantity // 2, f.price, f"half{f.symbol}")
        for f in fills
    ]
    rest = [
        _bought(f.symbol, EVE, OPEN, f.quantity - h.quantity, f.price, f"rest{f.symbol}")
        for f, h in zip(fills, half, strict=True)
    ]
    named = told([*half, *rest])
    assert not [n for n in named if n[0].startswith("rest")], "a month-end top-up was named"
    assert len([n for n in named if n[0].startswith("half")]) == 4
