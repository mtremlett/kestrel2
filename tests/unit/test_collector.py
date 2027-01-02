"""The collector: with fake vendors, one run writes a price cross-check, a macro series, an
earnings date and a timestamped headline into the one store; keys come from its environment
only and are never printed, and a source without a key is skipped, saying which."""

from __future__ import annotations

import dataclasses
import io
import json
import os
import re
import sqlite3
import sys
from collections.abc import Iterator
from contextlib import closing
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any
from urllib.error import HTTPError

import pytest

from desk import bars, collector
from desk.lines import LINES
from desk.store import Bar

NOW = datetime(
    2026, 11, 16, 22, 15, tzinfo=UTC
)  #: a Monday evening: its close and Friday's are asked
HIDDEN = "hidden123"
ANSWERS = {
    "api.massive.com": {"results": [{"T": "AAPL", "c": 190.5}, {"T": "ZZZZ", "c": 1}]},
    "api.tiingo.com": [{"date": "DAYT00:00:00.000Z", "close": 190.4}],
    "eodhd.com": [{"date": "DAY", "close": 51.2}],
    "alphavantage.co": {"Time Series (Daily)": {"2026-11-16": {"4. close": "52.3"}}},
    "api.stlouisfed.org": {"observations": [{"date": "2026-11-13", "value": "4.1"}]},
    "api.bls.gov": {
        "Results": {"series": [{"data": [{"year": "2026", "period": "M10", "value": "3"}]}]}
    },
    "apps.bea.gov": {
        "BEAAPI": {
            "Results": {"Data": [{"LineNumber": "1", "TimePeriod": "2026Q3", "DataValue": "2.1"}]}
        }
    },
    "api.eia.gov": {"response": {"data": [{"period": "2026-11-13", "value": 60.5}]}},
    "finnhub.io/api/v1/calendar": {"earningsCalendar": [{"date": "2026-11-19", "symbol": "NVDA"}]},
    "finnhub.io/api/v1/news": [{"datetime": 1763280000, "headline": "Markets rally"}],
    "api.marketaux.com": {"data": [{"published_at": "2026-11-16T09:30:00.000000Z", "title": "M"}]},
    "gnews.io": {"articles": [{"publishedAt": "2026-11-16T08:00:00Z", "title": "G"}]},
}


LISTED = "symbol,name,exchange,assetType,ipoDate,delistingDate,status"
ROWS = {
    "delisted": "OLDCO,Old Co,NYSE,Stock,1999-01-04,2026-11-10,Delisted",
    "active": "AAPL,Apple Inc,NASDAQ,Stock,1980-12-12,null,Active",
}


def _ask(address: str) -> bytes:
    assert HIDDEN in address
    if "LISTING_STATUS" in address:
        state = "delisted" if "state=delisted" in address else "active"
        return f"{LISTED}\n{ROWS[state]}\n".encode()
    if "EARNINGS_CALENDAR" in address:
        rows = (
            "symbol,name,reportDate",
            "NVDA,N,2026-11-19",
            "NVDA,N,2027-02-01",
            "ZZZZ,Z,2026-11-19",
        )
        return "\n".join(rows).encode()
    body = json.dumps(next(a for host, a in ANSWERS.items() if host in address))
    day = re.search(r"\d{4}-\d\d-\d\d", address)  # a price is told for the day asked
    return body.replace("DAY", day[0] if day else "").encode()


def _held(root: Path) -> dict[tuple[str, str], list[tuple[str, str]]]:
    with sqlite3.connect(root / bars.HISTORY) as store:
        rows = store.execute("SELECT kind, subject, at, value FROM fact").fetchall()
        raw = store.execute("SELECT count(*) FROM raw").fetchone()[0]
    assert raw > 0
    held: dict[tuple[str, str], list[tuple[str, str]]] = {}
    for kind, subject, at, value in rows:
        held.setdefault((kind, subject), []).append((at, value))
    return held


def test_one_run_writes_the_four_kinds_and_never_prints_a_key(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    env = {name + "_API_KEY": HIDDEN for name in collector.NAMES}
    assert collector.run(tmp_path, env, NOW, _ask) == 0
    assert collector.evening(tmp_path, env, NOW, _ask) == 0  # again, priced: nothing written twice
    held = _held(tmp_path)
    asked = [("2026-11-13", "190.5"), ("2026-11-16", "190.5")]  # Massive's two, then Tiingo's
    assert held[("price", "AAPL")] == asked + [("2026-11-13", "190.4"), ("2026-11-16", "190.4")]
    assert ("price", "ZZZZ") not in held  # a ticker the desk holds no line for
    audited = collector.LONDON[NOW.toordinal() % len(collector.LONDON)]
    assert held[("price", audited)] == [("2026-11-16", "51.2")]  # the day's London line
    second = collector.LONDON[(NOW.toordinal() + 1) % len(collector.LONDON)]
    assert held[("price", second)] == [("2026-11-16", "52.3")]  # and the turn after it
    assert held[("macro", "DGS10")] == [("2026-11-13", "4.1")]
    assert held[("macro", "UNRATE")] == [("2026-11-13", "4.1")]
    assert held[("macro", "LNS14000000")] == [("2026-10", "3")]
    assert held[("macro", "T10101-GDP")] == [("2026Q3", "2.1")]
    assert held[("macro", "RWTC")] == [("2026-11-13", "60.5")]
    assert held[("earnings", "NVDA")] == [("2026-11-19", "")] * 2  # Finnhub and Alpha agree
    assert ("2025-11-16T08:00:00+00:00", "Markets rally") in held[("news", "finnhub")]
    assert ("2026-11-16T09:30:00+00:00", "M") in held[("news", "marketaux")]
    out = capsys.readouterr()
    assert HIDDEN not in out.out + out.err


def test_a_source_without_a_key_is_skipped_by_name_and_no_key_at_all_is_a_miss(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert collector.run(tmp_path, {"FRED_API_KEY": HIDDEN}, NOW, _ask) == 0
    err = capsys.readouterr().err
    assert "no GNEWS_API_KEY: gnews skipped" in err
    assert ("macro", "DGS10") in _held(tmp_path)
    assert collector.run(tmp_path, {}, NOW, _ask) == 1


def test_the_evening_collection_whose_price_vendors_priced_no_line_ends_red_saying_so(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    evening = datetime(2026, 12, 21, 22, 15, tzinfo=UTC)  # a Monday after both closes
    vendors = [s for s in collector.SOURCES if s.name in ("tiingo", "eodhd")]
    assert len(vendors) == 2
    env = {f"{s.key}_API_KEY": HIDDEN for s in vendors}
    assert collector.evening(tmp_path, env, evening, lambda _address: b"[]") == 1
    assert "priced no line of 2026-12-21" in capsys.readouterr().err
    assert collector.prices(tmp_path, date(2026, 12, 21)) == ([], [])
    assert collector.evening(tmp_path, {"FRED_API_KEY": HIDDEN}, NOW, _ask) == 0
    assert "priced no line" not in capsys.readouterr().err


def test_a_vendor_that_fails_is_told_and_the_others_still_land(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    def ask(address: str) -> bytes:
        if "gnews" in address:
            raise OSError(address)
        return _ask(address)

    env = {name + "_API_KEY": HIDDEN for name in collector.NAMES}
    assert collector.run(tmp_path, env, NOW, ask) == 0  # the others were kept
    err = capsys.readouterr().err
    assert "gnews: OSError" in err
    assert HIDDEN not in err  # a fault's words may hold the address, and so the key
    assert ("macro", "DGS10") in _held(tmp_path)


def _refuse(address: str) -> bytes:
    raise HTTPError(address, 401, "no", None, io.BytesIO())  # type: ignore[arg-type]


def test_a_refusal_is_named_by_status_and_the_rest_is_kept_but_all_refusing_is_a_miss(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    def ask(address: str) -> bytes:
        return _refuse(address) if "marketaux" in address else _ask(address)

    env = {name + "_API_KEY": HIDDEN for name in collector.NAMES}
    assert collector.run(tmp_path, env, NOW, ask) == 0
    err = capsys.readouterr().err
    assert "marketaux: HTTP 401" in err and HIDDEN not in err
    assert ("price", "AAPL") in _held(tmp_path)
    assert collector.run(tmp_path, env, NOW + timedelta(days=1), _refuse) == 1
    err = capsys.readouterr().err
    assert "tiingo: HTTP 401" in err and "fred: HTTP 401" in err


def test_alpha_vantage_earnings_are_kept_raw_and_cross_checked_with_finnhub(tmp_path: Path) -> None:
    both = {"ALPHAVANTAGE_API_KEY": HIDDEN, "FINNHUB_API_KEY": HIDDEN}
    assert collector.run(tmp_path, both, NOW, _ask) == 0
    held = _held(tmp_path)  # raw answers were kept (its count is asserted there)
    assert held[("earnings", "NVDA")] == [("2026-11-19", "")] * 2  # two vendors, one date
    assert ("earnings", "ZZZZ") not in held  # a ticker the desk holds no line for
    assert ("2027-02-01", "") not in held[("earnings", "NVDA")]  # beyond the 14 days asked


def test_earnings_dates_that_disagree_between_finnhub_and_alpha_vantage_are_flagged(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "later").mkdir()
    both = {"ALPHAVANTAGE_API_KEY": HIDDEN, "FINNHUB_API_KEY": HIDDEN}
    assert collector.run(tmp_path, both, NOW, _ask) == 0
    assert "disagree" not in capsys.readouterr().err  # one date from both: nothing to say

    def _later(address: str) -> bytes:
        body = _ask(address)
        return body.replace(b"2026-11-19", b"2026-11-20") if b"reportDate" in body else body

    assert collector.run(tmp_path, both, NOW + timedelta(days=1), _later) == 0  # old dates agree
    err = capsys.readouterr().err
    assert "earnings NVDA disagree" in err and "2026-11-19" in err and "2026-11-20" in err


def test_earnings_dates_told_on_different_days_by_two_vendors_are_compared_as_known(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    def _later(address: str) -> bytes:
        body = _ask(address)
        return body.replace(b"2026-11-19", b"2026-11-20") if b"reportDate" in body else body

    assert collector.run(tmp_path, {"FINNHUB_API_KEY": HIDDEN}, NOW, _ask) == 0
    assert (
        collector.run(tmp_path, {"ALPHAVANTAGE_API_KEY": HIDDEN}, NOW + timedelta(days=1), _later)
        == 0
    )
    err = capsys.readouterr().err
    assert "earnings NVDA disagree" in err and "2026-11-19" in err and "2026-11-20" in err


def test_an_earnings_date_told_after_a_moment_is_unknown_at_that_moment(tmp_path: Path) -> None:
    both, week = {"ALPHAVANTAGE_API_KEY": HIDDEN, "FINNHUB_API_KEY": HIDDEN}, timedelta(days=7)
    assert collector.run(tmp_path, both, NOW, _ask) == 0

    def _added(address: str) -> bytes:  # a week on, Finnhub tells a second date
        if "calendar" not in address:
            return _ask(address)
        rows = [{"date": "2026-11-19", "symbol": "NVDA"}, {"date": "2026-11-26", "symbol": "NVDA"}]
        return json.dumps({"earningsCalendar": rows}).encode()

    assert collector.run(tmp_path, both, NOW + week, _added) == 0
    assert collector.known(tmp_path, "NVDA", NOW - timedelta(seconds=1)) == ()
    assert collector.known(tmp_path, "NVDA", NOW + week / 2) == (date(2026, 11, 19),)
    told = collector.known(tmp_path, "NVDA", NOW + week)
    assert told == (date(2026, 11, 19), date(2026, 11, 26))
    assert collector.known(tmp_path, "AAPL", NOW + week) == ()  # another line's dates are not its
    with pytest.raises(ValueError, match="no time zone"):
        collector.known(tmp_path, "NVDA", NOW.replace(tzinfo=None))


def test_a_macro_series_held_nowhere_is_asked_for_its_whole_history_once_then_only_its_newest(
    tmp_path: Path,
) -> None:
    whole = [{"date": f"{1990 + n // 12}-{n % 12 + 1:02d}-01", "value": str(n)} for n in range(40)]
    asked: list[str] = []

    def _fred(address: str) -> bytes:
        asked.append(address)
        rows = whole[-5:][::-1] if "limit=" in address else whole
        return json.dumps({"observations": rows}).encode()

    env = {"FRED_API_KEY": HIDDEN}
    assert collector.run(tmp_path, env, NOW, _fred) == 0
    assert len(collector.macro(tmp_path, "CPIAUCSL", NOW)) == 40
    first = [
        address
        for address in asked
        if "series_id=CPIAUCSL" in address and "output_type" not in address
    ]
    assert len(first) == 1 and "limit=" not in first[0], first
    asked.clear()
    later = NOW + timedelta(days=1)
    assert collector.run(tmp_path, env, later, _fred) == 0
    again = [
        address
        for address in asked
        if "series_id=CPIAUCSL" in address and "output_type" not in address
    ]
    assert len(again) == 1 and "limit=" in again[0], again
    assert len(collector.macro(tmp_path, "CPIAUCSL", later)) == 40


def test_a_macro_series_is_read_as_the_collector_knew_it_at_a_moment(tmp_path: Path) -> None:
    env, day = {"FRED_API_KEY": HIDDEN}, timedelta(days=1)

    def _fred(rows: list[dict[str, str]]) -> collector.Ask:
        return lambda _: json.dumps({"observations": rows}).encode()

    first = [{"date": "2026-11-12", "value": "."}, {"date": "2026-11-13", "value": "4.1"}]
    second = [{"date": "2026-11-13", "value": "4.2"}, {"date": "2026-11-16", "value": "4.3"}]
    assert collector.run(tmp_path, env, NOW, _fred(first)) == 0
    assert collector.run(tmp_path, env, NOW + day, _fred(second)) == 0
    assert collector.macro(tmp_path, "VIXCLS", NOW - timedelta(seconds=1)) == ()
    between = collector.macro(tmp_path, "VIXCLS", NOW + day / 2)  # '.' left out, never a zero
    assert between == ((date(2026, 11, 13), Decimal("4.1")),)
    later = collector.macro(tmp_path, "VIXCLS", NOW + day)
    assert later == ((date(2026, 11, 13), Decimal("4.2")), (date(2026, 11, 16), Decimal("4.3")))
    with pytest.raises(ValueError, match="no time zone"):
        collector.macro(tmp_path, "VIXCLS", NOW.replace(tzinfo=None))


def test_the_collector_keeps_the_three_month_vix_beside_the_one_month(tmp_path: Path) -> None:
    def _fred(address: str) -> bytes:
        value = "19.5" if "VXVCLS" in address else "16.2"
        rows = [{"date": "2026-11-12", "value": "."}, {"date": "2026-11-13", "value": value}]
        return json.dumps({"observations": rows}).encode()

    assert collector.run(tmp_path, {"FRED_API_KEY": HIDDEN}, NOW, _fred) == 0
    assert collector.macro(tmp_path, "VXVCLS", NOW) == ((date(2026, 11, 13), Decimal("19.5")),)
    assert collector.macro(tmp_path, "VIXCLS", NOW) == ((date(2026, 11, 13), Decimal("16.2")),)


def test_a_locked_history_store_is_named_with_its_wait_and_the_other_vendors_still_land(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(bars, "WAIT", 0.01)
    file, env = tmp_path / bars.HISTORY, {"FRED_API_KEY": HIDDEN, "GNEWS_API_KEY": HIDDEN}
    holder = sqlite3.connect(file, isolation_level=None)
    holder.execute("BEGIN EXCLUSIVE")  # held before the run: its start names the wait, loudly
    with pytest.raises(bars.StoreWait, match="waited 0.01 seconds for .*holder unknown"):
        collector.run(tmp_path, env, NOW, _ask)
    holder.execute("COMMIT")

    def ask(address: str) -> bytes:  # held while FRED answers, let go before GNEWS asks
        if holder.in_transaction != ("stlouisfed" in address):
            holder.execute("COMMIT" if holder.in_transaction else "BEGIN EXCLUSIVE")
        return _ask(address)

    assert collector.run(tmp_path, env, NOW, ask) == 0  # GNEWS was kept
    err = capsys.readouterr().err
    waiter = f"pid {os.getpid()} ({Path(sys.argv[0]).name or 'python'})"  # the collector waits
    assert f"fred: {waiter} waited 0.01 seconds for {file}, held by another (holder unknown)" in err
    assert (
        err.count("StoreWait") + err.count(" waited ") == 2 and HIDDEN not in err
    )  # once a source
    assert ("news", "gnews") in _held(tmp_path) and ("macro", "DGS10") not in _held(tmp_path)


def test_the_collector_names_itself_on_the_price_store_while_it_writes_and_clears_its_name_after(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """21 Dec 02:55: three jobs waited on the price store 'held by another (holder unknown)'.
    The collector writes that store with no tag, so a waiter can never be told it was the one."""
    file, seen = tmp_path / bars.HISTORY, []

    def read(subject: str, _answer: object, day: date) -> Iterator[collector.Fact]:
        seen.append(bars.holder(file))  # read inside the collector's one write
        yield collector.Fact(collector.PRICE, subject, str(day), "55.39")

    planted = collector.Source(
        "planted", "PLANTED", collector.PRICE, lambda key, _day: iter([("SGLN", key)]), read
    )
    monkeypatch.setattr(collector, "SOURCES", (planted,))
    assert collector.run(tmp_path, {"PLANTED_API_KEY": HIDDEN}, NOW, lambda _: b"{}") == 0
    assert seen == [seen[0]] * 2 and f"pid {os.getpid()}" in seen[0] and "planted" in seen[0]
    assert bars.holder(file) == "holder unknown"  # its name goes as its write ends


def test_a_waiter_refused_while_the_collector_writes_the_history_store_is_told_the_collectors_pid_and_source(  # noqa: E501 - the check is named by the card
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(bars, "WAIT", 0.01)
    file, seen = tmp_path / bars.HISTORY, []
    fred = next(s for s in collector.SOURCES if s.name == "fred")

    def read(
        subject: str, answer: Any, day: date
    ) -> Iterator[collector.Fact]:  # inside the collector's write
        other = sqlite3.connect(file, timeout=0, isolation_level=None)
        try:
            with bars.holding(file, "waiter", lambda: other.execute("BEGIN IMMEDIATE")):
                seen.append("not refused")
        except bars.StoreWait as wait:
            seen.append(str(wait))
        finally:
            other.close()
        return fred.read(subject, answer, day)

    monkeypatch.setattr(collector, "SOURCES", (dataclasses.replace(fred, read=read),))
    assert collector.run(tmp_path, {"FRED_API_KEY": HIDDEN}, NOW, _ask) == 0
    assert seen and all(f"held by: pid {os.getpid()}" in told for told in seen), seen
    assert all("source fred" in told and "holder unknown" not in told for told in seen), seen
    assert not list(tmp_path.glob("*.holder"))  # the collector's tag goes as its write ends


def test_a_run_after_the_close_asks_its_price_sources_for_that_days_session_and_the_canarys_reader_finds_it(  # noqa: E501 - the check is named by the card
    tmp_path: Path,
) -> None:
    """22 Dec: Monday's 22:15 run asked for Friday, so Tuesday's canary had no second opinion.
    Each market's sessions asked, by its own calendar; the one before is asked too (RB-468)."""
    env = {"MASSIVE_API_KEY": "k", "EODHD_API_KEY": "k"}  # one New York source, one London
    asked: list[str] = []

    def ask(address: str) -> bytes:
        asked.append(address)
        rows = [{"T": "AAPL", "c": 190.5}] if "massive" in address else []
        return json.dumps({"results": rows} if rows else []).encode()

    def run(home: Path, now: datetime) -> dict[str, set[str]]:
        asked.clear()
        home.mkdir()
        assert collector.run(home, env, now, ask) == 0
        days = {"New York": set[str](), "London": set[str]()}
        for address in asked:
            days["New York" if "massive" in address else "London"] |= set(
                re.findall(r"\d{4}-\d\d-\d\d", address)
            )
        return days

    evening = run(tmp_path / "evening", datetime(2026, 11, 16, 22, 15, tzinfo=UTC))
    assert all("2026-11-16" in days for days in evening.values()), evening
    priced, refused = collector.prices(tmp_path / "evening", date(2026, 11, 16))
    assert [p.subject for p in priced] == ["AAPL"] and not refused  # what the canary reads
    trading = run(tmp_path / "trading", datetime(2026, 11, 16, 15, 0, tzinfo=UTC))
    assert all("2026-11-13" in d and "2026-11-16" not in d for d in trading.values()), trading
    holiday = run(tmp_path / "holiday", datetime(2026, 11, 26, 22, 15, tzinfo=UTC))
    assert max(holiday["New York"]) == "2026-11-25", holiday  # Thanksgiving: its last session
    assert max(holiday["London"]) == "2026-11-26", holiday  # London traded that Thursday


def test_an_earnings_date_is_not_known_before_the_moment_it_was_told(tmp_path: Path) -> None:
    def _ask(address: str) -> bytes:
        rows = [{"date": "2026-12-09", "symbol": "NVDA"}] if "calendar" in address else []
        return json.dumps({"earningsCalendar": rows} if rows else []).encode()

    assert collector.run(tmp_path, {"FINNHUB_API_KEY": "k"}, NOW, _ask) == 0
    assert collector.known(tmp_path, "NVDA", NOW) == (date(2026, 12, 9),)
    assert collector.known(tmp_path, "NVDA", NOW - timedelta(seconds=1)) == ()


def test_each_named_economic_series_held_only_in_part_is_asked_whole_once_then_newest(
    tmp_path: Path,
) -> None:
    now = datetime(2026, 12, 23, 22, 0, tzinfo=UTC)
    whole = [{"date": f"{1990 + n // 12}-{n % 12 + 1:02d}-01", "value": str(n)} for n in range(60)]
    with sqlite3.connect(tmp_path / bars.HISTORY) as store:
        for table in collector.SCHEMA:
            store.execute(table)
        for n in range(30):  # as the old daily asks for the newest five left it
            at = str((now - timedelta(days=40 - n)).date())
            store.execute("INSERT INTO fact VALUES ('macro', 'fred', 'CPIAUCSL', ?, ?)", (at, n))
    asked: list[str] = []

    def _fred(address: str) -> bytes:
        asked.append(address)
        rows = whole[-5:][::-1] if "limit=" in address else whole
        return json.dumps({"observations": rows}).encode()

    env = {"FRED_API_KEY": HIDDEN}
    assert collector.run(tmp_path, env, now, _fred) == 0
    names = collector.SERIES
    assert len(names) == len(set(names)) == 76
    first = {
        s: [a for a in asked if f"series_id={s}&" in a + "&" and "output_type" not in a]
        for s in names
    }
    assert [s for s, got in first.items() if len(got) != 1 or "limit=" in got[0]] == []
    asked.clear()
    assert collector.run(tmp_path, env, now + timedelta(days=1), _fred) == 0
    later = {
        s: [a for a in asked if f"series_id={s}&" in a + "&" and "output_type" not in a]
        for s in names
    }
    assert [s for s, got in later.items() if len(got) != 1 or "limit=" not in got[0]] == []


def _asked_whole_once_then_newest(tmp_path: Path, names: list[str]) -> None:
    """Each series is asked whole on the first evening and only its newest on the next."""
    whole = [{"date": f"{1990 + n // 12}-{n % 12 + 1:02d}-01", "value": str(n)} for n in range(40)]
    asked: list[str] = []

    def _fred(address: str) -> bytes:
        asked.append(address)
        rows = whole[-5:][::-1] if "limit=" in address else whole
        return json.dumps({"observations": rows}).encode()

    for when, newest in ((NOW, False), (NOW + timedelta(days=1), True)):
        asked.clear()
        assert collector.run(tmp_path, {"FRED_API_KEY": HIDDEN}, when, _fred) == 0
        got = {s: [a for a in asked if f"series_id={s}&" in a] for s in names}
        assert {s: g for s, g in got.items() if len(g) != 1 or ("limit=" in g[0]) != newest} == {}
        assert {s: len(collector.macro(tmp_path, s, when)) for s in names} == dict.fromkeys(
            names, 40
        )


def test_the_uk_ten_year_gilt_yield_and_three_month_rate_are_asked_whole_once_then_newest(
    tmp_path: Path,
) -> None:
    uk = ["IRLTLT01GBM156N", "IR3TIB01GBM156N"]  # ten-year gilt yield, three-month rate
    _asked_whole_once_then_newest(tmp_path, uk)


def test_the_us_yields_dollar_rates_and_seven_interbank_rates_are_asked_whole_once_then_newest(
    tmp_path: Path,
) -> None:
    """Nine researched strategies wait on these free economic series (survey of 27 Dec)."""
    new = (
        "DGS3 DGS5 DGS7 T5YIE DEXUSEU DEXJPUS DEXUSUK DEXCAUS DEXSZUS DEXUSAL DEXUSNZ"
        " IR3TIB01USM156N IR3TIB01EZM156N IR3TIB01JPM156N IR3TIB01CAM156N IR3TIB01CHM156N"
        " IR3TIB01AUM156N IR3TIB01NZM156N"
    ).split()
    _asked_whole_once_then_newest(tmp_path, new)


def test_the_evening_collection_asks_each_waited_public_figure_once_and_a_first_print_only_from_its_release_day(  # noqa: E501 - the check is named by the card
    tmp_path: Path,
) -> None:
    firsts = (
        "RSAFS INDPRO HOUST PERMIT UNRATE CCSA NFCI HTRUCKSSAAR USCONS TEMPHELPS CPIAUCSL"
        " CPILFESL PPIACO"
    ).split()
    plain = "INTDSRUSM193N VXOCLS UMCSENT DGS1MO IRSTCI01USM156N".split()
    plain += [f"THREEFF{n}" for n in range(1, 11)]
    asked: list[str] = []

    def ask(address: str) -> bytes:
        asked.append(address)
        rows = [{"date": "2026-10-01", "value": "7.5", "realtime_start": "2026-11-13"}]
        return json.dumps({"observations": rows}).encode()

    collector.run(tmp_path, {"FRED_API_KEY": HIDDEN}, NOW, ask)
    assert len(set(asked)) == len(asked)
    named = [(a.split("series_id=")[1].split("&")[0], "output_type=4" in a) for a in asked]
    assert [s for s in firsts if named.count((s, True)) != 1] == []
    assert [s for s in plain if named.count((s, False)) != 1] == []
    # FRED's own window is today alone, which would date every old month's release today
    every = "realtime_start=1776-07-04&realtime_end=9999-12-31"
    assert all(every in a for a in asked if "output_type=4" in a)
    october = (date(2026, 10, 1), Decimal("7.5"), date(2026, 11, 13))
    assert collector.first_prints(tmp_path, "RSAFS", date(2026, 11, 12)) == ()
    assert collector.first_prints(tmp_path, "RSAFS", date(2026, 11, 13)) == (october,)


def test_us_inflation_is_kept_as_first_printed_with_its_release_day_and_never_seen_before_it(
    tmp_path: Path,
) -> None:
    now = datetime(2026, 11, 16, 22, 15, tzinfo=UTC)
    first = [
        {"date": "2026-09-01", "value": "323.9", "realtime_start": "2026-10-24"},
        {"date": "2026-10-01", "value": "324.8", "realtime_start": "2026-11-13"},
    ]
    revised = [{"date": "2026-09-01", "value": "324.2"}, {"date": "2026-10-01", "value": "325.0"}]
    asked: list[str] = []

    def ask(address: str) -> bytes:
        assert HIDDEN in address
        asked.append(address)
        rows = first if "output_type=4" in address else revised
        return json.dumps({"observations": rows}).encode()

    assert collector.run(tmp_path, {"FRED_API_KEY": HIDDEN}, now, ask) == 0
    prints = [a for a in asked if "output_type=4" in a]
    assert any("series_id=CPIAUCSL" in a for a in prints)
    assert all("1994-01-01" in a for a in prints)
    september = (date(2026, 9, 1), Decimal("323.9"), date(2026, 10, 24))
    october = (date(2026, 10, 1), Decimal("324.8"), date(2026, 11, 13))
    assert collector.first_prints(tmp_path, "CPIAUCSL", date(2026, 11, 12)) == (september,)
    assert collector.first_prints(tmp_path, "CPIAUCSL", date(2026, 11, 13)) == (september, october)
    assert collector.macro(tmp_path, "CPIAUCSL", now)[-1] == (date(2026, 10, 1), Decimal("325.0"))


def test_a_vendor_close_a_hundredfold_off_the_stores_close_of_its_day_is_not_entered_and_is_named(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """27 Dec: the evening collection entered every vendor close judged by its unit alone, so a
    close in pence for a line kept in pounds stood as the canary's second opinion. A close about a
    hundred times above or below the store's close of that day is not entered, and is named with
    both figures; one beside it, or one with no held close that day, is entered as today."""
    monday, friday = date(2026, 11, 16), date(2026, 11, 13)
    with bars.writing(tmp_path / bars.LIVE, bars.Source.IBKR) as held:
        for symbol in ("SPY", "AAPL", "QQQ"):
            line = next(x for x in LINES if x.symbol == symbol)
            held.days(line, [Bar(monday, *(Decimal(600),) * 4, 1000)])
    told = {"SPY": 600.2, "AAPL": 60000, "QQQ": 6}

    def ask(_: str) -> bytes:
        return json.dumps({"results": [{"T": s, "c": c} for s, c in told.items()]}).encode()

    now = datetime(2026, 11, 16, 22, 15, tzinfo=UTC)
    collector.run(tmp_path, {"MASSIVE_API_KEY": "k"}, now, ask)
    with closing(sqlite3.connect(tmp_path / bars.HISTORY)) as db:
        rows = db.execute("SELECT subject, at FROM price").fetchall()
    entered = {day: {s for s, at in rows if at == str(day)} for day in (monday, friday)}
    assert entered == {monday: {"SPY"}, friday: {"SPY", "AAPL", "QQQ"}}, entered
    said = capsys.readouterr().err
    for symbol, figure in (("AAPL", "60000"), ("QQQ", "6")):
        named = [x for x in said.splitlines() if x.startswith(f"{symbol} 2026-11-16")]
        tail = f"massive's {figure} refused: a hundredfold off the store's 600.0000"
        assert named and named[0].endswith(tail), said
    assert not [x for x in said.splitlines() if x.startswith("SPY")], said


def test_the_listing_status_of_every_us_symbol_is_kept_each_evening_and_a_leavers_last_day_read_as_known(  # noqa: E501 - the check is named by the card
    tmp_path: Path,
) -> None:
    env = {"ALPHAVANTAGE_API_KEY": HIDDEN}
    collector.run(tmp_path, env, NOW, _ask)
    with closing(sqlite3.connect(tmp_path / bars.HISTORY)) as store:
        rows = store.execute("SELECT source, subject FROM raw WHERE source LIKE '%-listing'")
        kept = sorted(rows.fetchall())
    assert kept == [("alphavantage-listing", "active"), ("alphavantage-listing", "delisted")]
    assert collector.listed(tmp_path, NOW) == {"AAPL": None, "OLDCO": date(2026, 11, 10)}
    assert collector.listed(tmp_path, NOW - timedelta(seconds=1)) == {}


def test_a_symbol_listed_again_reads_as_listed_and_half_a_listing_or_an_empty_one_is_not_taken(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    env = {"ALPHAVANTAGE_API_KEY": HIDDEN}

    def half(address: str) -> bytes:  # the left list is refused for the day's limit
        return b'{"Information": "limit"}' if "state=delisted" in address else _ask(address)

    collector.run(tmp_path, env, NOW, half)
    assert collector.listed(tmp_path, NOW) == {}  # who has left is not known yet

    def reused(address: str) -> bytes:
        if "state=delisted" not in address:
            return _ask(address)
        old = [
            f"{n},n,NYSE,Stock,1999-01-04,{d},Delisted"
            for n, d in (
                ("AAPL", "2001-02-02"),
                ("TWICE", "2020-03-03"),
                ("TWICE", "2010-03-03"),
                ("UNDATED", "null"),
            )
        ]
        return "\n".join([LISTED, *old, "CUT,Cut Short,NYSE"]).encode()

    day = timedelta(days=1)
    collector.run(tmp_path, env, NOW + day, reused)
    assert collector.listed(tmp_path, NOW + day) == {"AAPL": None, "TWICE": date(2020, 3, 3)}
    capsys.readouterr()
    collector.run(tmp_path, env, NOW + 2 * day, lambda _: b"{}")
    assert "alphavantage-listing: ValueError" in capsys.readouterr().err
    assert collector.listed(tmp_path, NOW + 2 * day) == collector.listed(tmp_path, NOW + day)


@pytest.mark.parametrize("refused", ["state=active", "state=delisted"])
def test_a_later_run_given_only_one_list_leaves_the_last_complete_pair_standing(
    tmp_path: Path, refused: str
) -> None:
    env, day = {"ALPHAVANTAGE_API_KEY": HIDDEN}, timedelta(days=1)
    collector.run(tmp_path, env, NOW, _ask)

    def moved(address: str) -> bytes:  # AAPL has left and NEWCO listed; one list is refused
        if refused in address:
            return b'{"Information": "limit"}'
        if "state=delisted" in address:
            return f"{LISTED}\nAAPL,A,NASDAQ,Stock,1980-12-12,2026-11-17,Delisted\n".encode()
        if "LISTING_STATUS" in address:
            return f"{LISTED}\nNEWCO,N,NYSE,Stock,2026-11-17,null,Active\n".encode()
        return _ask(address)

    collector.run(tmp_path, env, NOW + day, moved)
    assert collector.listed(tmp_path, NOW + day) == {"AAPL": None, "OLDCO": date(2026, 11, 10)}
