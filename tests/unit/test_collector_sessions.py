"""RB-468: the collector asks each vendor for the last session its own market has ENDED, by the
desk's one calendar, and again for one a vendor had not told yet; so the canary of the next
07:15 has its second opinion."""

from __future__ import annotations

import json
import re
from datetime import UTC, date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import pytest

from desk import audit, bars, collector, command, listing
from desk.lines import LINES
from desk.store import Bar

KEYS = {"MASSIVE_API_KEY": "k", "TIINGO_API_KEY": "k", "EODHD_API_KEY": "k"}
MON, TUE = date(2026, 12, 21), date(2026, 12, 22)
HOSTS = {"US": "api.massive.com", "LSE": "eodhd.com"}


def _day(address: str) -> str:
    return str(re.findall(r"\d{4}-\d\d-\d\d", address)[0])


@pytest.mark.parametrize(
    ("when", "london", "new_york"),
    [
        ("2026-12-21 22:15", "2026-12-21", "2026-12-21"),  # a weekday night: it named Friday
        ("2026-12-22 00:30", "2026-12-21", "2026-12-21"),
        ("2026-12-22 06:00", "2026-12-21", "2026-12-21"),
        ("2026-12-18 22:15", "2026-12-18", "2026-12-18"),  # Friday night, and its weekend
        ("2026-12-19 22:15", "2026-12-18", "2026-12-18"),
        ("2026-12-20 22:15", "2026-12-18", "2026-12-18"),
        ("2026-12-21 06:00", "2026-12-18", "2026-12-18"),
        ("2026-12-22 15:00", "2026-12-21", "2026-12-21"),  # both open: neither is asked for
        ("2026-12-22 16:34", "2026-12-21", "2026-12-21"),  # London's closing auction
        ("2026-12-22 16:35", "2026-12-22", "2026-12-21"),
        ("2026-12-24 12:34", "2026-12-23", "2026-12-23"),  # Christmas Eve: two half days
        ("2026-12-24 17:59", "2026-12-24", "2026-12-23"),
        ("2026-12-24 18:00", "2026-12-24", "2026-12-24"),
        ("2026-12-25 22:15", "2026-12-24", "2026-12-24"),
        ("2026-12-26 22:15", "2026-12-24", "2026-12-24"),
        ("2026-12-27 22:15", "2026-12-24", "2026-12-24"),
        ("2026-12-28 22:15", "2026-12-24", "2026-12-28"),  # London keeps Boxing Day on Monday
        ("2026-12-31 13:00", "2026-12-31", "2026-12-30"),  # London's half day, not New York's
        ("2026-12-31 22:15", "2026-12-31", "2026-12-31"),
        ("2027-01-01 22:15", "2026-12-31", "2026-12-31"),
        ("2027-01-04 06:00", "2026-12-31", "2026-12-31"),
        ("2026-11-26 22:15", "2026-11-26", "2026-11-25"),  # Thanksgiving, London open
        ("2026-08-31 21:15", "2026-08-28", "2026-08-31"),  # the August bank holiday, 22:15 UK
        ("2026-03-16 19:59", "2026-03-16", "2026-03-13"),  # New York on summer time, London not
        ("2026-03-16 20:00", "2026-03-16", "2026-03-16"),
        ("2026-10-27 19:59", "2026-10-27", "2026-10-26"),  # London on winter time, New York not
        ("2026-10-27 20:00", "2026-10-27", "2026-10-27"),
    ],
)
def test_each_market_is_asked_for_the_last_session_it_has_ended(
    tmp_path: Path, when: str, london: str, new_york: str
) -> None:
    now, asked = datetime.fromisoformat(when).replace(tzinfo=UTC), list[str]()
    tokyo = now.astimezone(timezone(timedelta(hours=9)))  # the same moment on another clock

    def ask(address: str) -> bytes:
        asked.append(address)
        return b"[]" if "eodhd" in address else b"{}"

    env = {name: "k" for name in ("MASSIVE_API_KEY", "EODHD_API_KEY")}
    for moment in (now, tokyo):
        asked.clear()
        collector.run(tmp_path, env, moment, ask)
        newest = {v: max(_day(a) for a in asked if host in a) for v, host in HOSTS.items()}
        assert newest == {"LSE": london, "US": new_york}


def _vendors(root: Path, now: datetime, published: date, ends: int = 0) -> list[str]:
    """One run, each vendor telling SPY at 600 up to the day it has published, and refusing
    (Massive) or silent (Tiingo) beyond it; it ends as `ends`. Returns the days asked of the two."""
    asked = list[str]()

    def ask(address: str) -> bytes:
        day = _day(address)
        if "eodhd" in address:
            return b"[]"
        asked.append(day)
        if day > str(published):
            if "massive" in address:
                raise OSError(address)
            return b"[]"
        if "massive" in address:
            return b'{"results": [{"T": "SPY", "c": 600}]}'
        return json.dumps([{"date": day, "close": 600}]).encode()

    assert collector.run(root, KEYS, now, ask) == ends
    return asked


def _store(root: Path) -> None:
    """The desk's own closes of Monday and Tuesday, and its kept listing in dollars."""
    with bars.writing(root / bars.LIVE, bars.Source.IBKR) as held:
        for line in (x for x in LINES if x.venue == "US"):
            days = (date(2026, 12, 18), MON, TUE)
            held.days(line, [Bar(day, *(Decimal(600),) * 4, 1000) for day in days])
    kept = root / "desk" / listing.KEPT
    kept.mkdir(parents=True)
    row = {"contract": "1", "exchange": "NASDAQ", "steps": [["0", "0.01"]], "magnifier": 1}
    rows = {line.symbol: row for line in LINES if line.venue == "US"}
    (kept / "2026-12-18.json").write_text(json.dumps(rows), encoding="utf-8")


def test_a_monday_night_run_gives_tuesday_mornings_canary_its_second_opinion(
    tmp_path: Path,
) -> None:
    _store(tmp_path)
    _vendors(tmp_path, datetime(2026, 12, 21, 22, 15, tzinfo=UTC), MON)
    assert command._last(TUE) == MON  # the session the 07:15 pre-flight sets the canary on
    assert audit.canary(tmp_path, MON).startswith("canary green")


def test_a_close_not_published_at_night_is_said_and_asked_again_until_it_is_told(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """At 22:15 no vendor has Monday yet: the canary stays Unknown. A run before the pre-flight
    asks again; if there was none, the next night's still does; once told, it is not asked."""
    _store(tmp_path)
    night = datetime(2026, 12, 21, 22, 15, tzinfo=UTC)
    _vendors(tmp_path, night, date(2026, 12, 18), ends=1)  # red that evening (RB-468)
    assert f"tiingo: no close of {MON} yet for" in (err := capsys.readouterr().err)
    assert "massive: OSError" in err and f"tiingo priced no line of {MON}" in err
    with pytest.raises(audit.Unknown, match="priced no line"):
        audit.canary(tmp_path, MON)
    asked = _vendors(tmp_path, night + timedelta(hours=8), MON)  # 06:15, the same session
    assert set(asked) == {str(MON)}  # Friday was told, so it is not asked again
    assert audit.canary(tmp_path, MON).startswith("canary green")
    assert " yet for SPY" not in capsys.readouterr().err
    assert _vendors(tmp_path, night + timedelta(hours=8, minutes=5), MON) == []

    (late := tmp_path / "late").mkdir()
    _store(late)
    _vendors(late, night, date(2026, 12, 18), ends=1)
    assert set(_vendors(late, night + timedelta(days=1), TUE)) == {str(MON), str(TUE)}
    assert audit.canary(late, MON).startswith("canary green")
