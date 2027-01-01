"""RB-1181: an ask the broker never heard is no refusal, so the store audit still names the free
day it left; the reference series, never asked of the broker, are not named."""

from collections.abc import Sequence
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from desk import audit, bars, fallbacks, history, lines, venues
from desk.lines import Line
from desk.store import Answer, Bar, Refused
from lab import universe

NIGHT = date(2027, 1, 7)


def _archive(line: Line, day: date) -> tuple[Bar, ...]:
    days = venues.sessions(line.venue, day - timedelta(20), day - timedelta(1))
    prices = [Decimal(100 + d.toordinal() % 3) for d in days]
    return tuple(Bar(d, p, p, p, p, 1000) for d, p in zip(days, prices, strict=True))


def test_only_a_shares_days_after_a_gateway_that_was_away_are_named_by_the_store_audit(
    tmp_path: Path,
) -> None:
    line = universe.SP500[0]

    def broker(wanted: Sequence[Line], _day: date) -> dict[Line, Answer]:
        return {x: Refused(f"{history.GATEWAY_AWAY}: restarting") for x in wanted}

    universe.nightly(tmp_path, NIGHT, (line,), _archive, broker=broker)
    since = len(venues.sessions(line.venue, audit.BROKER_FIRST, NIGHT - timedelta(1)))
    said = audit.audit(tmp_path / bars.LIVE)  # the reference series are the archive's by rule
    named = f"{since} faults ({since} from the free source and the broker never refused the day)"
    assert named in said, said
    assert set(lines.ARCHIVE_SERIES) == set(universe.REFERENCE_SERIES), "the master's record"


def test_a_silent_broker_is_no_refusal_and_its_later_true_one_clears_the_day(
    tmp_path: Path,
) -> None:
    """A fund's copy with dividends in, beside it, is the archive's by rule and never named."""
    path, day = tmp_path / bars.LIVE, audit.BROKER_FIRST
    share, copy = lines.held("US", "ABBV"), lines.held("US", f"ABBV{lines.TAG}")
    price = Decimal(100)
    with bars.writing(path, bars.Source.ARCHIVE) as opened:
        for line in (share, copy):
            opened.days(line, [Bar(day, price, price, price, price, 1000)])
    silent, true = f"{history.HISTORY_SILENCE} 45 s", "no such share"
    for why, worst in ((silent, "ABBV on US (daily) 1;"), (true, "none;")):
        fallbacks.keep(path, share, day, bars.Source.ARCHIVE, [f"ibkr: ABBV: {why}"])
        said = audit.audit(path)
        assert f"worst: {worst}" in said, said
