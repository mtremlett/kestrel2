"""THE REPLAY OF A ZOO STOP MOVED UNDER ITS FILL (RB-1132)."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import simcity_fills
from desk.broker import Fill
from desk.lines import TRADED
from desk.orders import Settings, stop_under
from desk.rollup import Candle
from desk.simcity_fills import Mismatch, replay


def test_a_zoo_buy_filled_off_its_signal_replays_at_the_stop_moved_under_its_fill(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """ISF's 24 Dec buy, on four bars (too few for an ATR), filled over its signal: the stop sent
    and the one restop moved under the fill both replay, any other is named; a differing fill is
    the command's last line, below a buy not judged."""
    line = next(x for x in TRADED if x.symbol == "ISF")
    on, start = date(2026, 12, 24), datetime(2026, 12, 24, 8, tzinfo=UTC)
    closes = [Decimal(c) for c in ("10.600", "10.590", "10.595", "10.646")]
    tick = Decimal("0.005")
    seen = [
        Candle(start + timedelta(minutes=15 * k), c, c + tick, c - tick, c, 1000, "")
        for k, c in enumerate(closes)
    ]
    oid, rates = "20261224-zoo_opening_range_15m-ISF-0845B", {"GBP": Decimal(1)}

    def fields(paid: str, stop: Decimal) -> list[str]:
        buy = Fill("e1", oid, "ISF", 1, Decimal(paid), on)
        kept, room = {f"{oid}-stop": stop}, Settings(Decimal(10_000))
        return [m.field for m in replay(lambda *_: seen, {}, [buy], kept, room, rates)]

    sent = stop_under(line, closes[-1])
    moved = stop_under(line, Decimal("10.656"))
    assert fields("10.656", sent) == [], "the stop it was sent with"
    assert fields("10.656", moved) == [], "the stop moved up under its fill"
    assert fields("10.656", sent - tick) == ["stop"], "a looser stop not named"
    assert fields("10.656", moved + tick) == ["stop"], "a tighter stop not named"
    assert fields("10.636", sent) == [], "filled lower, it keeps the stop it was sent with"
    lower = stop_under(line, Decimal("10.636"))
    assert fields("10.636", lower) == ["stop"], "a stop loosened under a lower fill not named"

    def differing(*_: object, unjudged: list[str], **__: object) -> tuple[Mismatch, ...]:
        unjudged.append("e2")
        return (Mismatch("e1", "stop", "9", "8"),)

    monkeypatch.setattr(simcity_fills, "replay", differing)
    monkeypatch.setattr("desk.keeper.saved", lambda *_: ({}, ()))
    monkeypatch.setattr("desk.command.rates", lambda *_: rates)
    assert simcity_fills.main({"KESTREL2_DATA": str(tmp_path)}) == 1
    first, _judged, last = capsys.readouterr().out.splitlines()
    assert first.startswith("fill e2: not judged")
    assert last.startswith("fill e1: stop recorded 9")
