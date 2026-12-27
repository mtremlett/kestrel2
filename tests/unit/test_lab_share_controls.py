"""The single-share design's two controls, made and printed by one command."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk.store import Bar
from lab.share_controls import Trade, chance_days, main, strongest_held

START = date(2024, 1, 1)


def _line(first: int, last: int, gain: float) -> list[Bar]:
    """Bars on days first to last, rising evenly by `gain` over the whole run."""
    span = last - first
    out = []
    for n in range(first, last + 1):
        c = Decimal(str(round(100 * (1 + gain * (n - first) / span), 6)))
        out.append(Bar(START + timedelta(n), c, c, c, c, 1000))
    return out


def test_chance_days_and_the_strongest_held_are_printed_by_one_command(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Ten sessions of AAA, a hold of three: chance days are the first seven, each reached."""
    bars = {
        "AAA": _line(0, 9, 0.30),
        "BBB": _line(0, 9, 0.10),
        "CCC": _line(0, 9, -0.10),
        "LATE": _line(8, 9, 0.90),
    }
    trades = [Trade("AAA", START + timedelta(9), 3)]
    first = chance_days(trades, bars, seed=7)
    assert first == chance_days(trades, bars, seed=7)
    assert [(t.share, t.hold) for t in first] == [("AAA", 3)]
    reached = {chance_days(trades, bars, seed=s)[0].day for s in range(200)}
    assert reached == {START + timedelta(n) for n in range(7)}
    assert strongest_held(bars, START + timedelta(9), 5, 2) == ("AAA", "BBB")
    with pytest.raises(ValueError, match="LATE"):
        chance_days([Trade("LATE", START + timedelta(9), 3)], bars, seed=7)
    prices = tmp_path / "prices.csv"
    prices.write_text(
        "share,day,close\n"
        + "".join(
            f"{name},{bar.day.isoformat()},{bar.close}\n"
            for name, line in bars.items()
            for bar in line
        ),
        encoding="utf-8",
    )
    made = tmp_path / "trades.csv"
    made.write_text(
        f"share,day,hold\nAAA,{(START + timedelta(9)).isoformat()},3\n", encoding="utf-8"
    )
    before = sorted(tmp_path.iterdir())
    assert main([str(prices), str(made), "--seed", "7", "--back", "5", "--count", "2"]) == 0
    out = capsys.readouterr().out
    assert f"chance AAA {first[0].day.isoformat()} 3" in out
    assert f"strongest {(START + timedelta(9)).isoformat()} AAA BBB" in out
    assert sorted(tmp_path.iterdir()) == before
