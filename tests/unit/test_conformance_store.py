"""A conformance run is sized from the desk's store (IBKR first), never from the archive alone."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from test_conformance import FRI, FX, ISF, MON, SPY, STAMP, VUAG, _fetch, _run, _today, _world

from desk import archive, conformance, conformance_parts, keeper
from desk import bars as hot_bars
from desk.lines import Line
from desk.orders import Refused
from desk.spans import Five
from desk.store import Bar


def test_a_run_is_sized_from_the_stores_bar_and_never_asks_the_archive(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    held: dict[Line, tuple[Bar, ...]] = {VUAG: (Bar(FRI, *(Decimal(110),) * 4, 400_000),)}
    monkeypatch.setattr(archive, "fetch", lambda *_: pytest.fail("the archive was asked"))
    monkeypatch.setattr(keeper, "saved", lambda _home, _day, _lines: (held, frozenset()))
    monkeypatch.setattr(hot_bars, "five", lambda *_: (Five(MON, *(Decimal(110),) * 4, 1),))
    run = conformance.plan([VUAG], SPY, MON.date(), FX, STAMP, tmp_path)
    assert run.first.price == Decimal(110)
    held[VUAG] = ()  # the store lacks it too: refused, named
    with pytest.raises(ValueError, match="VUAG: the store has no bar of 2026-11-13"):
        conformance.plan([VUAG], SPY, MON.date(), FX, STAMP, tmp_path)

    def stale(_home: Path, _day: date, _lines: object) -> None:
        raise keeper.Stale("VUAG: no LSE bars")

    monkeypatch.setattr(keeper, "saved", stale)
    with pytest.raises(ValueError, match="VUAG: the store has no bar"):
        conformance.plan([VUAG], SPY, MON.date(), FX, STAMP, tmp_path)


def test_a_run_with_no_live_store_names_the_missing_store_never_a_price_outage(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    held: dict[Line, tuple[Bar, ...]] = {VUAG: (Bar(FRI, *(Decimal(110),) * 4, 400_000),)}
    monkeypatch.setattr(keeper, "saved", lambda _home, _day, _lines: (held, frozenset()))
    with pytest.raises(FileNotFoundError, match="no store has been written there") as e:
        conformance.plan([VUAG], SPY, MON.date(), FX, STAMP, tmp_path)
    assert keeper.HOT in str(e.value)


def test_a_gap_under_the_last_close_puts_the_stop_under_the_market_not_the_close(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    held: dict[Line, tuple[Bar, ...]] = {VUAG: (Bar(FRI, *(Decimal("707.70"),) * 4, 400_000),)}
    monkeypatch.setattr(keeper, "saved", lambda _home, _day, _lines: (held, frozenset()))
    at = MON.replace(hour=9)

    def five(price: str) -> Callable[..., tuple[Five, ...]]:
        return lambda *_: (Five(at, *(Decimal(price),) * 4, 1),)

    monkeypatch.setattr(hot_bars, "five", five("640"))
    gapped = conformance.plan([VUAG], SPY, MON.date(), FX, STAMP, tmp_path)
    assert gapped.first.stop < 640 and gapped.second.stop < 640
    monkeypatch.setattr(hot_bars, "five", five("625"))  #: through the stop
    with pytest.raises(Refused, match="emergency rule"):
        conformance.plan([VUAG], SPY, MON.date(), FX, STAMP, tmp_path)
    monkeypatch.setattr(hot_bars, "five", five("710"))  #: a gap up keeps the stop under the close
    flat = conformance.plan([VUAG], SPY, MON.date(), FX, STAMP, tmp_path)
    assert flat.first.stop == Decimal("707.70") * Decimal("0.9")


def test_the_command_sizes_its_round_from_the_desks_store_never_the_archive(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _world(monkeypatch)

    def archive_gap(_line: Line, _before: date) -> None:
        raise AssertionError("the archive was asked")

    monkeypatch.setattr(archive, "fetch", archive_gap)
    asked: list[Path] = []

    def saved(
        home: Path, day: date, lines: list[Line]
    ) -> tuple[dict[Line, tuple[Bar, ...]], frozenset[Line]]:
        asked.append(home)
        return {x: _fetch(x, day) for x in lines}, frozenset()

    monkeypatch.setattr(keeper, "saved", saved)
    assert _run(tmp_path, MON, "london") == 0
    assert set(asked) == {tmp_path}
    assert "VUAG" in capsys.readouterr().out


def test_a_run_with_no_line_priced_today_does_nothing_and_names_each_line(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """O380, 8 Dec 08:42: IBKR refused the keeper's London five-minute rounds, so no line had a
    price of today and the run raised (DESK DOWN). It does nothing, says so, names each line."""
    _world(monkeypatch)
    monkeypatch.setattr(hot_bars, "five", lambda *_: ())
    assert _run(tmp_path, MON, "london") == 0
    said = capsys.readouterr().out
    assert "nothing done, no line has a price of today" in said and "ISF" in said and "VUAG" in said
    assert not list(tmp_path.rglob("trades-*"))  #: no order sent, no record begun
    monkeypatch.setattr(hot_bars, "five", lambda _p, line, *_: _today(line) if line == VUAG else ())
    assert _run(tmp_path, MON, "london") == 0  #: one line priced still trades
    assert "VUAG" in capsys.readouterr().out and list(tmp_path.rglob("trades-*"))
    for unpriced, barless in ((ISF, VUAG), (VUAG, ISF)):  #: mixed, in either order: a store fault
        five = {unpriced: (), barless: _today(barless)}
        held = {unpriced: _fetch(unpriced, MON.date()), barless: ()}
        monkeypatch.setattr(hot_bars, "five", lambda _p, line, *_, f=five: f[line])
        monkeypatch.setattr(keeper, "saved", lambda *_, h=held: (h, frozenset()))
        with pytest.raises(conformance_parts.Barless, match=barless.symbol):
            _run(tmp_path, MON, "london")
