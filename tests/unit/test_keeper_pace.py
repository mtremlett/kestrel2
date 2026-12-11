"""The keeper's polling ramp: a refusal halves it, a clean round raises it."""

from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars, keeper, live, paper
from desk.lines import LINES, POLLED_LINES, WATCHED, Line
from desk.spans import Timed

FLOOR, CEILING = keeper.POLLED[5]
FLOOR_60 = keeper.POLLED[60][0]


@pytest.mark.parametrize(
    ("minutes", "rate", "refusals", "expected"),
    [
        (5, FLOOR, 0, int(FLOOR * 1.25)),
        (5, 400, 1, 200),
        (5, FLOOR + 3, 3, FLOOR),
        (5, CEILING, 0, CEILING),
        (60, FLOOR_60, 0, int(FLOOR_60 * 1.25)),
    ],
)
def test_pace(minutes: int, rate: int, refusals: int, expected: int) -> None:
    """A refusal halves to the floor at least; a clean round rises to the ceiling at most."""
    assert keeper.pace(minutes, rate, refusals) == expected


def test_a_polled_run_raises_its_rate_only_on_a_round_that_asked_it_whole(tmp_path: Path) -> None:
    """A clean round that asked the whole rate raises it; one that could not (a venue shut, fewer
    lines than the rate) measured nothing and keeps it."""

    def ask(_line: Line, when: datetime) -> tuple[Timed, ...]:
        price = Decimal(5)
        return (Timed("1m", when - timedelta(minutes=1), price, price, price, price, 1),)

    keeper.polled(tmp_path, datetime(2026, 11, 17, 10, tzinfo=bars.EPOCH.tzinfo), 5, ask)
    assert (tmp_path / "polled_5.rate").read_text() == str(
        FLOOR
    )  # London only: part of the rate asked
    keeper.polled(tmp_path, datetime(2026, 11, 17, 15, tzinfo=bars.EPOCH.tzinfo), 5, ask)
    assert (tmp_path / "polled_5.rate").read_text() == str(
        int(FLOOR * 1.25)
    )  # both venues: the whole rate asked


@pytest.mark.parametrize("minutes", [5, 15, 60])
def test_a_polled_round_opens_its_own_client_never_the_live_one(
    minutes: int, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Each interval's door starts as POLLED_CLIENTS[minutes]: never keeper-live's 226."""
    opened: list[int] = []
    real = paper.Door

    def door(client: int) -> paper.Door:
        opened.append(client)
        return real(client)

    monkeypatch.setattr(paper, "Door", door)
    monkeypatch.setattr(keeper, "polled", lambda *_: "polled")
    now = datetime(2026, 11, 17, 10, tzinfo=bars.EPOCH.tzinfo)
    keeper.main(tmp_path, now, ["--polled", str(minutes)])
    assert opened == list(live.POLLED_CLIENTS[minutes]) and live.CLIENT not in opened


HIS_TEN = "AI3 3SMH SOX4 MUSK 3NVD 3AMD ICDU IUSU ICSU IESU".split()


def test_a_polled_round_at_its_floor_asks_every_polled_line_his_ten_too(tmp_path: Path) -> None:
    """At 15:00 UTC both venues are open: every polled line is asked once, his ten among them."""
    now = datetime(2026, 11, 17, 15, tzinfo=bars.EPOCH.tzinfo)
    asked: list[str] = []

    def ask(line: Line, when: datetime) -> tuple[Timed, ...]:
        asked.append(line.symbol)
        price = Decimal(5)
        return (Timed("1m", when - timedelta(minutes=1), price, price, price, price, 1),)

    words = keeper.polled(tmp_path, now, 5, ask)
    assert keeper.POLLED[5][0] == len(asked) == len({line.symbol for line in POLLED_LINES})
    assert sorted(asked) == sorted(line.symbol for line in POLLED_LINES)
    assert set(HIS_TEN) <= set(asked)
    assert f"{len(asked)} requests" in words
    assert not {line.symbol for line in WATCHED} & {line.symbol for line in LINES}
