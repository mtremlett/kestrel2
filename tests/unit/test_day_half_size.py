"""RB-1014: after his release of a big fall, the desk's buys are at half size."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from test_day_standing import ROOM, A, _keep, _rec

from desk import day, day_parts, orders

FELL, EVE, FREED = date(2025, 11, 3), date(2025, 11, 7), date(2025, 11, 10)
LATER = date(2026, 2, 16)  #: over sixty London trading days after the release


def _buy(root: Path, on: date, shares: int) -> None:
    """A buy at 50 pounds a share, a line's room being a fifth of ROOM's 10,000: 2,000."""
    order = orders.Order("a-0", A, shares, Decimal(50), Decimal(1), Decimal(49))
    orders.gate(order, ROOM, {}, day.standing(root, on))


def test_after_his_release_a_line_takes_half_its_room_until_sixty_days_and_the_pot_is_up(
    tmp_path: Path,
) -> None:
    fell = _rec(FELL, -3_000, own=Decimal(-3_000), zoo=Decimal(0))
    _keep(tmp_path, fell)
    release = tmp_path / day_parts.FALL_RELEASE
    release.write_text(f"{FREED}\n", "utf-8")
    assert day.standing(tmp_path, EVE).resumed is None, "a release not yet due"
    with pytest.raises(orders.Refused, match="after buying began again"):
        _buy(tmp_path, FREED, 30)
    _buy(tmp_path, FREED, 19)
    assert day.standing(tmp_path, FREED, zoo=True).resumed is None
    with pytest.raises(orders.Refused, match="after buying began again"):
        _buy(tmp_path, LATER, 30)  #: the days have passed, the pot is no higher
    zoo_won = _rec(date(2025, 11, 11), 500, own=Decimal(0), zoo=Decimal(500))
    _keep(tmp_path, fell, zoo_won)
    with pytest.raises(orders.Refused, match="after buying began again"):
        _buy(tmp_path, LATER, 30)  #: the zoo's gain is not the desk's pot
    _keep(tmp_path, fell, zoo_won, _rec(date(2025, 11, 12), 100))
    with pytest.raises(orders.Refused, match="after buying began again"):
        _buy(tmp_path, date(2025, 11, 20), 30)  #: the pot is up, the days have not passed
    _buy(tmp_path, LATER, 30)
    release.unlink()
    _keep(tmp_path, _rec(FELL, 100))
    assert day.standing(tmp_path, FREED).resumed is None
    _buy(tmp_path, FREED, 30)
