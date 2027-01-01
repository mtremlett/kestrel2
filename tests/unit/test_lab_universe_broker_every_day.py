"""RB-1181: every day the night takes from the archive after asking the broker keeps the
broker's words, not only the last session, so the store audit can say where each came from."""

from collections.abc import Sequence
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from desk import audit, bars, fallbacks, history, venues
from desk.lines import Line
from desk.store import Answer, Bar, Refused
from lab import universe, universe_broker

NIGHT = date(2027, 1, 7)  #: sessions from 30 December on are in the broker's ask
NONE_SUCH = "the broker's 162: HMDS query returned no data"


def _archive(line: Line, day: date) -> tuple[Bar, ...]:
    days = venues.sessions(line.venue, day - timedelta(20), day - timedelta(1))
    prices = [Decimal(100 + d.toordinal() % 3) for d in days]
    return tuple(Bar(d, p, p, p, p, 1000) for d, p in zip(days, prices, strict=True))


def test_every_day_the_archive_fills_after_the_broker_was_heard_passes_the_store_audit(
    tmp_path: Path,
) -> None:
    refused, short = universe.SP500[:2]  # one the broker refuses, one it gives less a day of
    gap = date(2026, 12, 31)

    def broker(wanted: Sequence[Line], day: date) -> dict[Line, Answer]:
        return {
            line: Refused(NONE_SUCH)
            if line == refused
            else tuple(b for b in _archive(line, day) if b.day != gap)
            for line in wanted
        }

    def archive(line: Line, day: date) -> tuple[Bar, ...]:
        return _archive(line, day) if line in (refused, short) else ()  # no reference series

    universe.nightly(tmp_path, NIGHT, (refused, short), archive, broker=broker)
    said = audit.audit(tmp_path / bars.LIVE)
    assert "broker never refused" not in said, said


def test_only_a_heard_broker_explains_earlier_days_and_only_the_free_ones_it_was_asked_for(
    tmp_path: Path,
) -> None:
    path, line, last = tmp_path / bars.LIVE, universe.SP500[0], date(2027, 1, 6)
    first = NIGHT - history.RECENT  # the first day of the ask, and a session
    theirs, free = date(2027, 1, 5), (first - timedelta(1), first, date(2027, 1, 4), last)
    one = Decimal(100)
    for source, days in ((bars.Source.ARCHIVE, free), (bars.Source.IBKR, (theirs,))):
        with bars.writing(path, source) as opened:
            opened.daily(line, [Bar(d, one, one, one, one, 1000) for d in days])
    for away in (f"{history.GATEWAY_AWAY}: no gateway", f"AAA: {history.HISTORY_SILENCE} 60 s"):
        universe_broker.unfilled(path, line, NIGHT, set(), Refused(away))
    assert [row["day"] for row in fallbacks.read(path)] == [str(last)] * 2
    universe_broker.unfilled(path, line, NIGHT, set(), Refused(NONE_SUCH))
    told = [(row["day"], row["why"]) for row in fallbacks.read(path)[2:]]
    assert told == [(str(day), [f"ibkr: {NONE_SUCH}"]) for day in free[1:]]
