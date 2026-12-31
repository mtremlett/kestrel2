"""A refusal heard on the night's second ask is kept; a line never heard is not counted as one."""

from collections.abc import Sequence
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from desk import history, venues
from desk.lines import Line
from desk.store import Answer, Bar, Refused
from lab import universe

NIGHT = date(2026, 11, 16)
NONE_SUCH = "the broker's 200: No security definition has been found for the request"


def _archive(line: Line, day: date) -> tuple[Bar, ...]:
    days = venues.sessions(line.venue, day - timedelta(20), day - timedelta(1))
    prices = [Decimal(100 + d.toordinal() % 3) for d in days]
    return tuple(Bar(d, p, p, p, p, 1000) for d, p in zip(days, prices, strict=True))


def test_a_refusal_heard_on_the_second_ask_is_kept_and_explains_the_line(tmp_path: Path) -> None:
    heard, late, never = universe.SP500[:3]
    asks: list[Line] = []

    def broker(wanted: Sequence[Line], day: date) -> dict[Line, Answer]:
        out: dict[Line, Answer] = {}
        for line in wanted:
            asks.append(line)
            if line == heard:
                out[line] = _archive(line, day)
            elif line == late and asks.count(line) > 1:
                out[line] = Refused(NONE_SUCH)
            else:
                out[line] = Refused(f"{history.GATEWAY_AWAY}: it fell silent")
        return out

    said = universe.nightly(tmp_path, NIGHT, (heard, late, never), _archive, broker=broker)
    assert asks.count(late) == 2
    assert f"{late.symbol}: ibkr: {NONE_SUCH}" in said, said
    assert f"no refusal on record: {never.symbol}, " in said, said
