"""The holding's replay, given the word paper, sets the shares its own rule aims at beside the
shares paper really bought, line by line, and names a line further off than the re-set's band."""

from __future__ import annotations

import csv
import random
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from desk import balanced, book, command, keeper, venues
from desk.broker import Pretend
from desk.lines import Line
from desk.orders import REAL_MONEY_LINES, Settings
from desk.store import Bar
from lab import balanced_replay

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


def test_papers_real_buys_are_set_beside_the_replays_own_aim_line_by_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root, prices = tmp_path / command.ROOT, _prices()
    ask = [str(tmp_path), "paper"]
    with pytest.raises(ValueError, match="no desk's folder"):  #: a wrong folder is not "no buy"
        balanced_replay.main(ask)
    root.mkdir()
    saved = {line: [b for b in bars if b.day < OPEN] for line, bars in prices.items()}
    monkeypatch.setattr(keeper, "saved", lambda *_: (saved, frozenset()))
    book.record_rates(root, OPEN, RATES)

    assert balanced_replay.main(ask) == 0
    said = capsys.readouterr().out
    assert "no buy of the holding" in said, said  #: nothing compared is never told as agreeing
    assert "agree" not in said, said

    broker, sent = Pretend(prices, {}), list[book.Sent]()
    broker.open(OPEN)
    balanced.trade(root, broker, (OPEN, None), saved, RATES, sent, ROOM)
    bought = {f.symbol: f.quantity for f in book.fills(root)}
    assert set(bought) == set(SWINGS), sent
    files = sorted(p.relative_to(tmp_path) for p in tmp_path.rglob("*"))

    assert balanced_replay.main(ask) == 0
    said = capsys.readouterr().out
    for symbol, n in bought.items():  #: a line each: its name, the day and paper's own shares
        (line,) = [x for x in said.splitlines() if x.startswith(f"{symbol} {OPEN}")]
        assert f"paper {n}" in line and "replay " in line, line
    assert "4 of 4 lines agree" in said.splitlines()[-1], said

    ledger = root / "ledger.csv"
    with ledger.open(newline="", encoding="utf-8") as kept:
        rows = list(csv.reader(kept))

    def told(i: int, shares: int | None) -> tuple[int, str]:
        """The answer with row i's shares changed, or the row left out: paper never bought it."""
        wrong = [list(r) for n, r in enumerate(rows) if n != i or shares is not None]
        if shares is not None:
            wrong[i][3] = str(shares)
        with ledger.open("w", newline="", encoding="utf-8") as write:
            csv.writer(write).writerows(wrong)
        return balanced_replay.main(ask), capsys.readouterr().out.splitlines()[-1]

    for i in range(1, 5):  #: each line in turn far past the band, under and over, or not bought
        n = int(rows[i][3])
        for shares in (n // 2, n * 2, None):
            ended, last = told(i, shares)
            assert ended == 1, f"{rows[i][2]} at {shares} shares was passed"
            assert "3 of 4 lines agree" in last and rows[i][2] in last, last
        assert told(i, n - 1)[0] == 0, "one share is inside the band"
    assert sorted(p.relative_to(tmp_path) for p in tmp_path.rglob("*")) == files  #: only told

    short = {line: bars[-200:] for line, bars in saved.items()}
    monkeypatch.setattr(keeper, "saved", lambda *_: (short, frozenset()))
    with pytest.raises(ValueError, match="under a year of closes"):  #: no aim is never an aim of 0
        balanced_replay.main(ask)
