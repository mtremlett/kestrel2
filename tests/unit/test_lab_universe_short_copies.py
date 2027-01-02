"""A tickets' copy with dividends that comes a session short is asked again the same night."""

from collections import Counter
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars, venues
from desk.lines import TAG, Line
from desk.store import Bar
from lab import universe, universe_broker

DAY = date(2026, 11, 13)


def _bars(line: Line, day: date) -> tuple[Bar, ...]:
    """Sessions before the day, no two running at one price."""
    days = venues.sessions(line.venue, day - timedelta(20), day - timedelta(1))
    prices = [Decimal(100 + n % 3) for n in range(len(days))]
    return tuple(Bar(d, p, p, p, p, 1000) for d, p in zip(days, prices, strict=True))


def test_a_tickets_copy_a_session_short_is_whole_by_the_nights_end(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    copies = {ln.symbol: ln for ln in universe.FUNDS_ADJUSTED}
    mine = next(
        ln for ln in universe_broker.tickets(universe.UNIVERSE) if ln.symbol + TAG in copies
    )
    twin = copies[mine.symbol + TAG]
    monkeypatch.setattr(universe, "FUNDS_ADJUSTED", (twin,))
    monkeypatch.setattr(universe, "SHARES_ADJUSTED", ())
    monkeypatch.setattr(universe, "LONDON_ADJUSTED", ())
    monkeypatch.setattr(universe, "REFERENCE_SERIES", universe.REFERENCE_SERIES[:1])
    asks: Counter[str] = Counter()

    def whole(line: Line, day: date, **_: date) -> tuple[Bar, ...]:
        """The free source has the last session's close later in the night, not at its start."""
        asks[line.symbol] += 1
        short = line.symbol == twin.symbol and asks[line.symbol] == 1
        return _bars(line, day)[: -1 if short else None]

    universe.nightly(tmp_path, DAY, (mine,), _bars, whole=whole)
    path = tmp_path / bars.LIVE
    assert bars.daily(path, mine)[-1].day == date(2026, 11, 12), "the traded price is whole"
    held = bars.daily(path, twin)[-1].day
    assert held == date(2026, 11, 12), f"its copy with dividends ends on {held}"


def test_only_a_short_copy_is_asked_again_past_its_kept_answer_and_one_still_short_is_named(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The real archive keeps an answer in its home and reads it back: so does this one."""
    copies = {ln.symbol: ln for ln in universe.FUNDS_ADJUSTED}
    read = [ln for ln in universe_broker.tickets(universe.UNIVERSE) if ln.symbol + TAG in copies]
    late, never, sound = read[:3]
    monkeypatch.setattr(universe, "FUNDS_ADJUSTED", [copies[ln.symbol + TAG] for ln in read[:3]])
    monkeypatch.setattr(universe, "SHARES_ADJUSTED", ())
    monkeypatch.setattr(universe, "LONDON_ADJUSTED", ())
    monkeypatch.setattr(universe, "REFERENCE_SERIES", universe.REFERENCE_SERIES[:1])
    kept: dict[tuple[str, Path | None], tuple[Bar, ...]] = {}
    asks: Counter[str] = Counter()

    def whole(line: Line, day: date, *, since: date, home: Path | None = None) -> tuple[Bar, ...]:
        assert since < day
        asks[line.symbol] += 1
        first = not any(name == line.symbol for name, _ in kept)
        short = line.symbol == never.symbol + TAG or (line.symbol == late.symbol + TAG and first)
        return kept.setdefault((line.symbol, home), _bars(line, day)[: -1 if short else None])

    said = universe.nightly(tmp_path, DAY, read[:3], _bars, whole=whole)
    final = capsys.readouterr().out.split("; not final: ")[1].split("night: ")[0]
    assert all(f"{ln.symbol} (its copy with dividends)" in final for ln in (late, never))
    assert f"{sound.symbol} (its copy" not in final
    assert [asks[ln.symbol + TAG] for ln in (late, never, sound)] == [2, 2, 1]
    held = bars.daily(tmp_path / bars.LIVE, copies[late.symbol + TAG])[-1].day
    assert held == date(2026, 11, 12), "the second ask is not answered from the first's kept one"
    named = said.split("; with dividends still a session short: ")[1].split(";")[0]
    assert named == never.symbol + TAG
