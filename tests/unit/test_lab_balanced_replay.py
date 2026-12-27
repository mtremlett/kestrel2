"""The plain four-asset holding's replay and its swing, written down before it trades (RB-1010)."""

from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk.lines import TAG, Line
from desk.store import Bar

SWINGS = {"VUAG": 0.1, "SGLN": 0.2, "CMOD": 0.2, "IDTL": 0.4}
DAYS = [d for n in range(760) if (d := date(2024, 1, 1) + timedelta(n)).weekday() < 5]
RATES = dict.fromkeys(DAYS, Decimal("0.8"))  #: pounds a dollar, the same every day


def _bars(yearly: float) -> list[Bar]:
    """A line up one day and down the next by the daily move its yearly swing is made of."""
    price, out = 100.0, list[Bar]()
    for n, on in enumerate(DAYS):
        p = Decimal(str(round(price, 4)))
        out.append(Bar(on, p, p, p, p, 10**7))
        price *= 1 + yearly / 252**0.5 * (1 if n % 2 == 0 else -1)
    return out


def test_lines_of_a_known_swing_replay_to_that_swing_and_it_is_kept_once_with_its_date(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    held = {symbol: _bars(swing) for symbol, swing in SWINGS.items()}

    def door(line: Line) -> Sequence[Bar]:
        """The history's one door: every line, and its dividends-in twin but the bonds'."""
        if line.symbol == f"IDTL{TAG}":
            raise ValueError(f"{line.symbol} is not held")
        return held[line.symbol.removesuffix(TAG)]

    from lab import balanced_replay

    assert balanced_replay.main([str(tmp_path)], door=door, rates=RATES) == 0
    path = tmp_path / "judge" / "balanced_replay.json"
    first = path.read_bytes()
    kept = json.loads(first)
    #: pounds of 4, 2, 2 and 1, all moving together: 4x10 + 2x20 + 2x20 + 1x40, over 9
    invested = (4 * 0.1 + 2 * 0.2 + 2 * 0.2 + 1 * 0.4) / 9
    assert kept["yearly_swing_of_invested"] == pytest.approx(invested, rel=0.05)
    #: three pounds in a hundred at risk, each stop a tenth under: three tenths of the capital
    assert kept["yearly_swing_of_capital"] == pytest.approx(0.3 * invested, rel=0.05)
    assert kept["costs_pounds"] > 0
    assert kept["dividends_missing"] == ["IDTL"]
    assert date.fromisoformat(kept["made"]) and kept["last"] == DAYS[-1].isoformat()
    assert "IDTL" in capsys.readouterr().out
    held["VUAG"] = _bars(0.5)
    assert balanced_replay.main([str(tmp_path)], door=door, rates=RATES) == 1
    assert path.read_bytes() == first  #: what was predicted is never written over
