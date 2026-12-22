"""Contract tests for desk.t212_watch: his live account watched, one Telegram for each state new
since the last look (a fill, a stop, a take-profit, an RSI or CCI past its line), none again while
it holds (his 20 Dec)."""

from __future__ import annotations

import csv
import json
import re
import sqlite3
from collections.abc import Callable, Iterable, Mapping, Sequence
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars, messenger, venues
from desk.book_parts import keep
from desk.lines import Line
from desk.spans import Timed
from desk.store import Bar
from desk.t212 import KEY_FILE, Client, Refused, Side, keys
from desk.t212_watch import (
    Priced,
    Reader,
    begun,
    cci_of,
    ended,
    failed,
    rsi_of,
    store_bars,
    tell,
    watch,
    zones,
)

ISIN = "GB00BH4HKS39"
LINE = Line("TST", "LSE", "GBP", 1, isin=ISIN)
AT = datetime(2026, 12, 21, 10, 0, tzinfo=UTC)
TODAY = AT.date()


def _bars(closes: Sequence[str | int], end: date = TODAY) -> list[Bar]:
    """Daily bars of these closes, the last on `end` (the look's own day unless said)."""
    closes = list(closes)
    day = end - timedelta(len(closes) - 1)
    return [
        Bar(day + timedelta(i), Decimal(c), Decimal(c) + 1, Decimal(c) - 1, Decimal(c), 1000)
        for i, c in enumerate(closes)
    ]


def test_rsi_and_cci_read_their_known_answers_and_name_the_zone_past_each_line() -> None:
    rising = _bars(range(100, 130))
    assert rsi_of([b.close for b in rising]) == 100
    assert rsi_of([b.close for b in rising[:14]]) is None  #: fifteen closes needed
    assert cci_of(_bars([100] * 25)) is None  #: a flat line has no CCI
    # twenty typical prices 1..20: mean 10.5, mean deviation 5, so CCI = 9.5 / 0.075
    assert cci_of(_bars(range(1, 21))) == Decimal("9.5") / Decimal("0.075")
    assert set(zones(rising)) == {"RSI", "CCI"}
    assert zones(rising)["RSI"][0] == zones(rising)["CCI"][0] == "overbought"
    falling = _bars(range(130, 100, -1))
    assert zones(falling)["RSI"] == ("oversold", Decimal(0))
    wavy = _bars([100, 101] * 15)
    assert zones(wavy) == {}


def _minutes(at: datetime, opened: int = 100, high: int = 100) -> list[Timed]:
    """Twenty sessions of one-minute bars about 100 with a normal dip of 10%, then the look's own
    day from its open, the newest bar two minutes old."""

    def bar(day: date, clock: time, o: int, h: int, low: int) -> Timed:
        start, dear = datetime.combine(day, clock, UTC), Decimal(o)
        return Timed("1m", start, dear, Decimal(h), Decimal(low), dear, 100)

    out = []
    for day in venues.sessions("LSE", TODAY - timedelta(days=28), TODAY - timedelta(days=1)):
        out += [bar(day, time(8), 100, 100, 99), bar(day, time(9), 100, 100, 90)]
        out.append(bar(day, time(16, 29), 100, 100, 100))
    if at.time() >= time(8):
        out.append(bar(TODAY, time(8), opened, high, opened))
        out.append(bar(TODAY, (at - timedelta(minutes=2)).time(), opened, opened, opened))
    return out


def _fresh(read: Reader, at: datetime, opened: int = 100, high: int = 100) -> Reader:
    """The reader given, with one-minute bars up to the look."""
    return lambda line, stored: (
        _minutes(at, opened, high) if stored == "1m" else read(line, stored)
    )


def _client(
    shares: int, price: float, stop: float | None = 97, covers: int | None = None
) -> Client:
    """His account: a holding, and a pending stop on all of it unless said (None: no stop; a
    stop at 0: his orders are refused)."""
    pending = [
        {"ticker": "TSTl_EQ", "type": "STOP", "quantity": -(covers or 100), "stopPrice": stop}
    ]
    answers = {
        "/equity/orders": pending if stop else [],
        "/equity/metadata/instruments": [
            {"ticker": "TSTl_EQ", "isin": ISIN, "currencyCode": "GBP"}
        ],
        "/equity/portfolio": [
            {
                "ticker": "TSTl_EQ",
                "quantity": shares,
                "averagePrice": 100,
                "currentPrice": price,
                "initialFillDate": "2026-12-01T16:11:51.000+00:00",
            }
        ][:shares],
    }

    def wire(address: str, _headers: Mapping[str, str]) -> bytes:
        path = address.removeprefix(Side.LIVE.value)
        if stop == 0 and path == "/equity/orders":
            raise Refused("Trading 212 answered 403 to /equity/orders")
        return json.dumps(answers[path]).encode()

    env = {f"TRADING212_LIVE_API_{part}": "fake" for part in ("KEY", "SECRET")}
    return Client(Side.LIVE, env, wire)


def test_each_new_state_is_told_once_and_again_only_after_it_has_cleared(tmp_path: Path) -> None:
    said: list[str] = []

    def post(text: str) -> int:
        said.append(text)
        return len(said)

    calm: Sequence[Bar] = _bars([100, 101] * 30)
    spans: dict[str, Sequence[Priced]] = {}

    def read(line: Line, stored: str) -> Sequence[Priced]:
        assert line is LINE
        return spans.get(stored, calm)

    def look(shares: int, price: int, minute: int) -> list[str]:
        said.clear()
        watch(
            tmp_path,
            _client(shares, price),
            {ISIN: LINE},
            _fresh(read, AT + timedelta(minutes=minute)),
            lambda _l: calm,
            post,
            AT + timedelta(minutes=minute),
        )
        return list(said)

    first = look(10, 100, 0)
    assert len(first) == 1 and first[0].startswith("T212 FILL: TST held 10 shares at £100.00")
    assert look(10, 101, 5) == []  #: nothing new: nothing told
    assert [s.split(":")[0] for s in look(15, 101, 10)] == ["T212 FILL"]  #: a second buy
    stop = look(15, 90, 15)
    assert len(stop) == 1 and stop[0].startswith("T212 STOP: TST £90.00 at or under its stop")
    assert look(15, 90, 20) == []
    spans["15m"] = _bars(range(130, 100, -1))
    back, *told = look(15, 100, 25)
    assert "BACK OVER ITS STOP" in back and "its stop is £97.00" in back
    assert sorted(t.split(":")[0] for t in told) == ["T212 CCI OVERSOLD", "T212 RSI OVERSOLD"]
    assert "TST 15m RSI 0.0, price £100.00" in " ".join(told)
    assert look(15, 100, 30) == []
    del spans["15m"]
    assert look(15, 100, 35) == []  #: cleared, not told
    spans["15m"] = _bars(range(130, 100, -1))
    assert len(look(15, 100, 40)) == 2  #: a new crossing, told again
    del spans["15m"]
    tp = look(15, 113, 42)
    assert len(tp) == 1 and tp[0].startswith("T212 TP3: TST £113.00: AT TP3: sell all\nPrice"), tp
    assert "newest dated price £100.00 at Mon 21 Dec 10:40 UK, 2 min old." in tp[0]
    assert look(0, 100, 45) == ["T212 FILL: TST no longer held"]


def test_a_refused_telegram_is_told_again_at_the_next_look(tmp_path: Path) -> None:
    def refuses(_text: str) -> int:
        raise messenger.Undelivered("refused, 502")

    calm: Sequence[Bar] = _bars([100, 101] * 30)
    with pytest.raises(ValueError, match="not delivered"):  #: such a look has failed
        watch(
            tmp_path,
            _client(10, 100),
            {ISIN: LINE},
            _fresh(lambda _l, _s: calm, AT),
            lambda _l: calm,
            refuses,
            AT,
        )
    said: list[str] = []

    def post(text: str) -> int:
        said.append(text)
        return 1

    later = AT + timedelta(minutes=5)
    watch(
        tmp_path,
        _client(10, 100),
        {ISIN: LINE},
        _fresh(lambda _l, _s: calm, later),
        lambda _l: calm,
        post,
        later,
    )
    assert len(said) == 1 and "10:00 UK, T212 FILL: TST held 10" in said[0]


def test_his_key_file_fills_only_the_names_the_environment_lacks(tmp_path: Path) -> None:
    names = [f"TRADING212_LIVE_API_{p}" for p in ("KEY", "SECRET")]
    assert keys({"X": "1"}, tmp_path / KEY_FILE) == {"X": "1"}
    (tmp_path / KEY_FILE).write_text(json.dumps({names[0]: "filed", names[1]: "filed2"}))
    got = keys({names[0]: "env", "X": "1"}, tmp_path / KEY_FILE)
    assert got == {names[0]: "env", names[1]: "filed2", "X": "1"}


def test_a_holding_that_cannot_be_planned_is_still_told_as_a_fill_and_never_as_gone(
    tmp_path: Path,
) -> None:
    said: list[str] = []

    def post(text: str) -> int:
        said.append(text)
        return len(said)

    calm: Sequence[Bar] = _bars([100, 101] * 30)
    for minute in (0, 5):
        watch(
            tmp_path,
            _client(10, 100),
            {},
            lambda _l, _s: calm,
            lambda _l: calm,
            post,
            AT + timedelta(minutes=minute),
        )
    fill, unchecked, data = said  #: and what cannot be measured on a line with no prices, once
    assert fill.startswith(
        "PRICE AGE NOT KNOWN, T212 FILL: TST held 10 shares at £100.00, now £100.00"
    )
    assert "NOT PLANNED" in fill and "T212 STOP NOT CHECKED: TST" in unchecked
    assert "normal dip not known" in data


def test_a_span_unread_short_or_stale_is_told_never_read_as_calm(tmp_path: Path) -> None:
    said: list[str] = []

    def post(text: str) -> int:
        said.append(text)
        return len(said)

    calm: Sequence[Bar] = _bars([100, 101] * 30, date(2026, 11, 29))  #: stale by 21 Dec

    def read(_line: Line, stored: str) -> Sequence[Priced]:
        if stored == "1h":
            raise LookupError("the store never held 1h bars")
        return calm[:5] if stored == "4h" else calm

    bars = _fresh(read, AT)
    watch(tmp_path, _client(10, 100), {ISIN: LINE}, bars, lambda _l: calm, post, AT)
    data = sorted(s for s in said if s.startswith("T212 DATA"))
    assert [d.split(":")[1].split()[1] for d in data] == ["15m", "1d", "1h", "4h", "5m"], data
    assert "5 bars, 20 needed" in " ".join(data) and "never held" in " ".join(data)


class Phone:
    """His account looked at through a fake door: the messages of each look, by its minute."""

    def __init__(self, home: Path, day: int = 21) -> None:
        self.home, self.said, self.day = home, [""], day
        self.out, self.tries = False, 0  #: Telegram is out, and how often it was asked

    def _post(self, text: str) -> int:
        self.tries += 1
        if self.out:
            raise messenger.Undelivered("refused, 502")
        self.said.append(text)
        return len(self.said)

    def look(
        self,
        client: Client,
        clock: time,
        read: Reader | None = None,
        daily: Callable[[Line], Sequence[Bar]] | None = None,
    ) -> list[str]:
        self.said = []
        at = datetime.combine(date(2026, 12, self.day), clock, UTC)
        calm = _bars([100, 101] * 30)
        bars = read or _fresh(lambda _l, _s: calm, at)
        watch(self.home, client, {ISIN: LINE}, bars, daily or (lambda _l: calm), self._post, at)
        return self.said


def _calm(_line: Line, _span: str) -> Sequence[Priced]:
    return _bars([100, 101] * 30)


def test_a_gap_up_holding_is_told_sell_half_once_and_a_holding_with_no_stop_is_told_unprotected(
    tmp_path: Path,
) -> None:
    phone = Phone(tmp_path)

    def gapped(minute: int, high: int = 110) -> Reader:
        return _fresh(_calm, AT + timedelta(minutes=minute), 106, high)

    phone.look(_client(10, 100, 97), time(7, 30))
    told = phone.look(_client(10, 107, 97), time(10), gapped(0))
    gaps = [t for t in told if "GAP UP" in t]
    assert len(gaps) == 1, told
    assert "SELL HALF now, 5 of your 10 shares. Then set the stop on the rest at £99.00" in gaps[0]
    assert not [t for t in told if "RAISE STOP" in t]  #: its level is in the gap's own message
    assert phone.look(_client(10, 107, 97), time(10, 3), gapped(3)) == []
    gone = phone.look(_client(10, 107, None), time(10, 6), gapped(6))
    assert (
        len(gone) == 1
        and "T212 UNPROTECTED: TST £107.00: you have no pending stop: set one at £99.00" in gone[0]
    )
    assert phone.look(_client(10, 107, None), time(10, 9), gapped(9)) == []
    sold = phone.look(_client(5, 107, 99), time(10, 12), gapped(12))
    assert [t.split(":")[0] for t in sold] == ["T212 FILL"]  #: half gone: never half again
    raised = phone.look(_client(5, 112, 99), time(10, 15), gapped(15, 115))
    assert len([t for t in raised if "raise yours from £99.00 to £103.50" in t]) == 1, raised
    assert phone.look(_client(5, 112, 99), time(10, 18), gapped(18, 115)) == []


def test_a_stop_too_tight_is_told_once_and_stops_unread_are_told_never_called_missing(
    tmp_path: Path,
) -> None:
    phone = Phone(tmp_path)
    tight = phone.look(_client(10, 100, 98), time(10))
    (words,) = [t for t in tight if "T212 STOP TOO TIGHT: TST" in t]
    assert "move it down to £97.00" in words  #: the one stop that counts
    assert phone.look(_client(10, 100, 98), time(10, 3)) == []
    unread = phone.look(_client(10, 100, 0), time(10, 6))
    assert len(unread) == 1 and "403" in unread[0] and "UNPROTECTED" not in unread[0]
    (again,) = phone.look(_client(10, 100, 98), time(10, 9))  #: and not TOO TIGHT told twice
    assert "read again" in again


def test_one_look_never_tells_him_two_different_sales(tmp_path: Path) -> None:
    def kinds(name: str, price: int, opened: int) -> list[str]:
        phone = Phone(tmp_path / name)
        phone.look(_client(10, 100, 97), time(7, 30))
        read = _fresh(_calm, AT, opened, 110)
        told = phone.look(_client(10, price, None), time(10), read)
        assert not [t for t in told if "set one at" in t and ("sell all" in t or price == 90)]
        return sorted(t.split(":")[0] for t in told)

    assert kinds("gap", 113, 106) == ["T212 GAP UP", "T212 UNPROTECTED"]  #: his 21 Dec rule
    assert kinds("top", 113, 100) == ["T212 TP3", "T212 UNPROTECTED"]
    assert kinds("low", 96, 106) == ["T212 STOP", "T212 UNPROTECTED"]  #: no trail told yet
    assert kinds("stop", 90, 100) == ["T212 STOP", "T212 UNPROTECTED"]


def test_after_a_gap_the_trail_replaces_the_plans_stop_and_a_price_across_it_is_told_once(
    tmp_path: Path,
) -> None:
    phone = Phone(tmp_path)
    phone.look(_client(10, 100, 97), time(7, 30))
    prices, told = (107.0, 100, 98, 99.5, 98), []
    for i, price in enumerate(prices):  #: trail 99.00; the plan's stop is lifted to about 103
        at = AT + timedelta(minutes=3 * i)
        told += phone.look(_client(10, price, 97), at.time(), _fresh(_calm, at, 106, 110))
    assert not [t for t in told if "T212 STOP: " in t or "T212 TP" in t], told
    assert len([t for t in told if "TRAIL HIT" in t]) == 1, told
    assert not [t for t in told if "RAISE STOP" in t]


def test_a_price_that_may_be_a_split_gives_no_sale_and_the_trail_stands_after(
    tmp_path: Path,
) -> None:
    phone = Phone(tmp_path)

    def look(price: float, minute: int) -> list[str]:
        read = _fresh(_calm, AT + timedelta(minutes=minute), 106, 110)
        return phone.look(_client(10, price, 97), time(10, minute), read)

    look(107, 0)
    odd = look(200, 3)
    assert [t.split(":")[0] for t in odd] == ["T212 NOT SURE"], odd
    assert look(200, 6) == []
    after = look(98, 9)
    assert any("T212 STOP CHECKED AGAIN: TST" in t for t in after), after
    hit = [t for t in after if "sell" in t.lower()]
    assert len(hit) == 1 and "TRAIL HIT" in hit[0] and "£99.00" in hit[0], hit


def test_a_memory_that_does_not_parse_is_begun_again(tmp_path: Path) -> None:
    (tmp_path / "guide.csv").write_text(f'{ISIN},"{{""day"": ""2026-12-21""}}"\n')
    assert Phone(tmp_path).look(_client(10, 100, 97), time(10))


def test_a_state_file_cut_short_or_a_locked_store_never_silences_the_watch(tmp_path: Path) -> None:
    phone = Phone(tmp_path)
    phone.look(_client(10, 100, 97), time(10))
    for name in ("last.csv", "guide.csv"):
        (tmp_path / name).write_text('{"IE00', encoding="utf-8")

    def locked(_line: Line, _span: str) -> Sequence[Priced]:
        raise sqlite3.OperationalError("database is locked")

    told = phone.look(_client(10, 90, 97), time(10, 3), locked)
    assert [t for t in told if "T212 STOP: TST £90.00" in t], told


def test_a_stop_told_on_a_late_price_says_late_first(tmp_path: Path) -> None:
    phone = Phone(tmp_path)
    late = _fresh(_calm, AT - timedelta(minutes=12))
    told = phone.look(_client(10, 90, 97), time(10), late)
    stop = [t for t in told if "T212 STOP: " in t]
    assert len(stop) == 1 and stop[0].startswith("LATE by 14 min, T212 STOP: TST £90.00"), told
    assert "14 min old: LATE" in stop[0]


def test_a_watch_that_keeps_failing_says_so_once_an_hour(tmp_path: Path) -> None:
    said: list[str] = []

    def post(text: str) -> int:
        said.append(text)
        return len(said)

    for minute in range(0, 48, 3):
        begun(tmp_path, post, AT + timedelta(minutes=minute))
        failed(tmp_path, "Trading 212 answered 401")
        assert len(said) == (minute >= 9)  #: a failure or two are only tried again
    assert "T212 WATCH FAILED 3 looks" in said[0] and said[0].endswith("answered 401")
    begun(tmp_path, post, AT + timedelta(hours=1))
    begun(tmp_path, post, AT + timedelta(hours=2))  #: the look before was killed: no reason kept
    assert len(said) == 3 and said[2].endswith("it did not end")

    def refuses(_text: str) -> int:
        raise messenger.Undelivered("refused, 502")

    ended(tmp_path, refuses, AT + timedelta(hours=2))
    begun(tmp_path, post, AT + timedelta(hours=3))  #: no false alarm while the word is owed
    ended(tmp_path, post, AT + timedelta(hours=3))
    ended(tmp_path, post, AT + timedelta(hours=3))
    assert len(said) == 4 and "T212 WATCH BACK" in said[3]
    for minute in range(3, 15, 3):
        begun(tmp_path, post, AT + timedelta(hours=3, minutes=minute))
    assert len(said) == 5 and "T212 WATCH FAILED 3 looks" in said[4]
    ended(tmp_path, post, AT + timedelta(hours=3, minutes=20))
    for minute in range(23, 35, 3):  #: and again, within the hour of the last alarm
        begun(tmp_path, post, AT + timedelta(hours=3, minutes=minute))
    assert len(said) == 7 and "T212 WATCH FAILED 3 looks" in said[6]


def test_the_minute_that_dates_a_price_is_read_from_the_store_itself(tmp_path: Path) -> None:
    bar = Timed("1m", AT, *(Decimal(100),) * 4, 5)
    with bars.writing(tmp_path / bars.LIVE) as round_:
        round_.timed(LINE, "1m", [bar])
    assert list(store_bars(tmp_path, LINE, "1m", AT + timedelta(minutes=2))) == [bar]


def test_the_state_kept_in_the_old_form_is_read_so_no_fill_is_told_again(tmp_path: Path) -> None:
    phone = Phone(tmp_path)
    phone.look(_client(10, 100, 97), time(10))
    was = csv.reader((tmp_path / "last.csv").read_text(encoding="utf-8").splitlines())
    old = {key: json.loads(value) for key, value in was if key}
    (tmp_path / "last.json").write_text(json.dumps(old, indent=1), encoding="utf-8")
    for kept in tmp_path.glob("last*.csv"):
        kept.unlink()
    assert phone.look(_client(10, 100, 97), time(10, 3)) == []


def test_the_table_comes_before_eight_and_at_a_quarter_past_two_once_each_trading_day(
    tmp_path: Path,
) -> None:
    phone = Phone(tmp_path)

    def tables(client: Client, clock: time) -> list[str]:
        return [t for t in phone.look(client, clock) if t.startswith("T212 TABLE")]

    assert tables(_client(10, 100, 80), time(7, 36)) == []
    phone.out = True
    with pytest.raises(ValueError, match="1 message not delivered"):
        phone.look(_client(10, 100, 80), time(7, 40))
    phone.out = False  #: refused, it comes at the next look, made anew
    (morning,) = tables(_client(10, 100, 80), time(7, 42))
    assert morning.startswith("T212 TABLE morning, Mon 21 Dec 07:42 UK, 1 holding\n\nTST: ")
    assert "TST: RAISE STOP TO £97.00\n" in morning and "LATE" in morning
    assert "Its stop £97.00 (agreed). Yours £80.00, 20.0% or £200 under the price" in morning
    assert "Normal dip 10.0%. Next target TP1 £" in morning
    assert tables(_client(10, 100, 80), time(7, 45)) == []
    assert tables(_client(10, 100, 80), time(14, 12)) == []
    (afternoon,) = tables(_client(10, 100, None), time(14, 15))
    assert "TST: NO STOP: you have no pending stop: set one at £97.00\n" in afternoon
    phone.day = 25
    assert tables(_client(10, 100, 80), time(7, 42)) == []  #: Christmas Day


def test_an_empty_account_still_gets_its_table(tmp_path: Path) -> None:
    assert "0 holdings" in Phone(tmp_path).look(_client(0, 100), time(7, 45))[0]


def test_an_old_record_cut_short_is_begun_again(tmp_path: Path) -> None:
    (tmp_path / "last.json").write_text('{"IE00', encoding="utf-8")
    told = Phone(tmp_path).look(_client(10, 100, 97), time(10))
    assert [t.split(":")[0] for t in told] == ["T212 FILL", "T212 DATA"]


def _locked(_line: Line) -> Sequence[Bar]:
    raise sqlite3.OperationalError("database is locked")


def test_a_holding_whose_stop_cannot_be_checked_is_told_when_it_begins_and_when_it_ends(
    tmp_path: Path,
) -> None:
    phone, account = Phone(tmp_path), _client(10, 100, 97)
    phone.look(account, time(10))
    under = _client(10, 90, 97)  #: under its stop, and the daily store locked: the look has failed
    with pytest.raises(ValueError, match="daily bars of TST not read"):
        phone.look(under, time(10, 3), daily=_locked)
    sale, unread = phone.said  #: the stop he was told still counts, and is still watched
    assert unread.startswith("T212 PLAN NOT READ: TST") and "locked" in unread
    assert "still £97.00" in unread and sale.startswith("T212 STOP: TST £90.00")
    with pytest.raises(ValueError, match="not read"):
        phone.look(under, time(10, 6), daily=_locked)
    assert phone.said == []
    back = phone.look(under, time(10, 9))
    assert any(t.startswith("T212 STOP CHECKED AGAIN: TST") for t in back), back


def test_a_locked_daily_store_still_tells_a_trailing_stop_that_is_hit(tmp_path: Path) -> None:
    phone = Phone(tmp_path)

    def gapped(minute: int) -> Reader:
        return _fresh(_calm, AT + timedelta(minutes=minute), 106, 110)

    phone.look(_client(10, 107, 97), time(10), gapped(0))
    with pytest.raises(ValueError, match="not read"):
        phone.look(_client(10, 98, 97), time(10, 3), gapped(3), _locked)
    assert [t for t in phone.said if "TRAIL HIT" in t and "£99.00" in t], phone.said


def test_a_holding_the_desk_has_no_plan_for_is_told_apart_and_is_no_failed_look(
    tmp_path: Path,
) -> None:
    def never(_line: Line) -> Sequence[Bar]:
        raise LookupError("the store never held daily bars for TST")

    for name, daily in (("none", lambda _l: list[Bar]()), ("never", never)):
        told = Phone(tmp_path / name).look(_client(10, 100, 88), time(10), daily=daily)
        assert [t.split(":")[0] for t in told] == ["T212 FILL", "T212 STOP NOT CHECKED"]


def test_a_state_file_unreadable_hides_no_sale_and_one_not_replaced_repeats_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    phone = Phone(tmp_path)
    phone.look(_client(10, 100, 97), time(10))
    (tmp_path / "last.csv").write_text('{"IE00', encoding="utf-8")
    (told,) = phone.look(_client(0, 100), time(10, 3))
    assert told == "T212 FILL: TST no longer held"

    def held_open(path: Path, rows: Iterable[Sequence[object]]) -> None:
        if path.name == "last.csv":
            raise PermissionError("open in another program")
        keep(path, rows)

    monkeypatch.setattr("desk.t212_watch.keep", held_open)
    assert len(phone.look(_client(10, 100, 97), time(10, 6))) == 1
    assert phone.look(_client(10, 100, 97), time(10, 9)) == []


def test_a_record_lost_whole_says_a_sale_may_have_gone_untold(tmp_path: Path) -> None:
    phone = Phone(tmp_path)
    phone.look(_client(10, 100, 97), time(10))
    for kept in tmp_path.glob("last*.csv"):
        kept.write_text('{"IE00', encoding="utf-8")
    told = phone.look(_client(0, 100), time(10, 3))
    assert len(told) == 1 and "T212 DATA" in told[0] and "sold since" in told[0]
    assert phone.look(_client(0, 100), time(10, 6)) == []


def test_an_empty_account_kept_in_one_copy_alone_is_not_a_sale_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    phone = Phone(tmp_path)
    phone.look(_client(10, 100, 97), time(10))

    def held_open(path: Path, rows: Iterable[Sequence[object]]) -> None:
        if path.name == "last.csv":
            raise PermissionError("open in another program")
        keep(path, rows)

    monkeypatch.setattr("desk.t212_watch.keep", held_open)
    assert phone.look(_client(0, 100), time(10, 3)) == ["T212 FILL: TST no longer held"]
    assert phone.look(_client(0, 100), time(10, 6)) == []


def test_a_stop_touched_and_cleared_while_telegram_was_out_is_told_after_with_its_time(
    tmp_path: Path,
) -> None:
    phone = Phone(tmp_path)
    phone.look(_client(10, 100, 97), time(10))
    phone.out = True
    with pytest.raises(ValueError, match="1 message not delivered"):
        phone.look(_client(10, 90, 97), time(10, 3))
    with pytest.raises(ValueError, match="2 messages not delivered"):
        phone.look(_client(10, 100, 97), time(10, 6))  #: over its stop again, and still untold
    phone.out = False
    told, back = phone.look(_client(10, 100, 97), time(10, 9))
    assert "BACK OVER ITS STOP" in back  #: in their order, each with its time
    assert told.startswith("SENT LATE, of Mon 21 Dec 10:03 UK, T212 STOP: TST £90.00"), told
    assert phone.look(_client(10, 100, 97), time(10, 12)) == []


def test_a_gap_and_a_sale_untold_are_told_after_and_a_long_outage_never_holds_a_look(
    tmp_path: Path,
) -> None:
    phone = Phone(tmp_path)

    def gapped(minute: int) -> Reader:
        return _fresh(_calm, AT + timedelta(minutes=minute), 106, 110)

    phone.look(_client(10, 100, 97), time(7, 30))
    phone.out = True
    with pytest.raises(ValueError, match="not delivered"):
        phone.look(_client(10, 107, 97), time(10), gapped(0))
    with pytest.raises(ValueError, match="not delivered"):
        phone.look(_client(0, 107), time(10, 3), gapped(3))
    phone.tries = 0
    with (tmp_path / "unsent.csv").open(encoding="utf-8", newline="") as rows:
        owed = list(csv.reader(rows))
    keep(tmp_path / "unsent.csv", [*owed, *([f"x{i}", owed[-1][1]] for i in range(9))])
    keep(tmp_path / "unsent.copy.csv", [*owed, *([f"x{i}", owed[-1][1]] for i in range(9))])
    with pytest.raises(ValueError, match="not delivered"):
        phone.look(_client(0, 107), time(10, 6), gapped(6))
    assert phone.tries == 3  #: each try may wait: no more than three a look
    phone.out = False
    told = " | ".join(phone.look(_client(0, 107), time(10, 9), gapped(9)))
    assert "of Mon 21 Dec 10:00 UK, T212 GAP UP: TST" in told
    assert "of Mon 21 Dec 10:03 UK, T212 FILL: TST no longer held" in told


def test_a_newest_copy_of_no_bytes_falls_back_to_the_other(tmp_path: Path) -> None:
    phone = Phone(tmp_path)
    phone.look(_client(10, 100, 97), time(10))
    newest = max(tmp_path.glob("last*.csv"), key=lambda p: p.stat().st_mtime_ns)
    newest.write_bytes(b"")
    assert phone.look(_client(10, 100, 97), time(10, 3)) == []
    newest = max(tmp_path.glob("last*.csv"), key=lambda p: p.stat().st_mtime_ns)
    newest.write_bytes(b"")
    assert phone.look(_client(0, 100), time(10, 6)) == ["T212 FILL: TST no longer held"]


def _levels(said: Sequence[str], which: str) -> set[str]:
    """Each amount named as the holding's one stop in the messages of these kinds."""
    named = r"(?:its stop(?: is)?|set one at) (£[0-9.]+)"
    return {m for t in said if which in t for m in re.findall(named, t)}


@pytest.mark.parametrize("stop", [None, 0, 104])
def test_every_new_level_of_his_stop_is_told_whatever_pending_stop_he_has(
    tmp_path: Path, stop: int | None
) -> None:
    phone = Phone(tmp_path)

    def gapped(minute: int, high: int) -> Reader:
        return _fresh(_calm, AT + timedelta(minutes=minute), 106, high)

    phone.look(_client(10, 100, stop), time(7, 30))
    phone.look(_client(10, 107, stop), time(10), gapped(0, 110))
    phone.look(_client(5, 107, stop), time(10, 3), gapped(3, 110))
    told = phone.look(_client(5, 112, stop), time(10, 6), gapped(6, 115))
    assert [t for t in told if "£103.50" in t], told  #: the level the desk now holds him to
    assert phone.look(_client(5, 112, stop), time(10, 9), gapped(9, 115)) == []


def test_a_trail_that_first_starts_days_after_its_gap_is_told_when_it_takes_the_stops_place(
    tmp_path: Path,
) -> None:
    phone = Phone(tmp_path)
    phone.look(_client(10, 100, 104), time(7, 30))
    phone.day = 22

    def late(_line: Line, stored: str) -> Sequence[Priced]:
        at = datetime(2026, 12, 22, 10, 0, tzinfo=UTC)
        if stored != "1m":
            return _bars([100, 101] * 30, at.date())
        day = Timed("1m", datetime(2026, 12, 21, 16, 29, tzinfo=UTC), *(Decimal(106),) * 4, 100)
        now = Timed("1m", at - timedelta(minutes=2), *(Decimal(106),) * 4, 100)
        return [*_minutes(AT, 106, 110), day, now]

    told = phone.look(_client(10, 107, 104), time(10), late)
    assert [t for t in told if "£99.00" in t and "stop" in t], told


def test_stops_that_stay_unread_are_told_each_day_with_what_is_off_and_when_they_are_back(
    tmp_path: Path,
) -> None:
    phone = Phone(tmp_path)
    phone.look(_client(10, 100, 97), time(10))
    (first,) = phone.look(_client(10, 100, 0), time(10, 3))
    assert "cannot see one that is missing or too tight" in first and "403" in first
    assert phone.look(_client(10, 100, 0), time(10, 6)) == []
    phone.day = 22
    again = phone.look(_client(10, 100, 0), time(10))
    assert len([t for t in again if "your pending stops cannot be read" in t]) == 1
    (back,) = phone.look(_client(10, 100, 97), time(10, 3))
    assert "read again" in back


def test_unprotected_fill_and_stop_name_one_number_for_one_holding(tmp_path: Path) -> None:
    phone = Phone(tmp_path)
    told = phone.look(_client(10, 100, None), time(10))  #: agreed £97.00, one dip under £90.00
    assert _levels(told, "FILL") == _levels(told, "UNPROTECTED") == {"£97.00"}, told
    sale = phone.look(_client(10, 96, None), time(10, 3))
    assert _levels(sale, "T212 STOP") == {"£97.00"}, sale


def test_a_doubt_that_ends_with_no_plan_says_the_stop_is_not_checked(tmp_path: Path) -> None:
    phone = Phone(tmp_path)
    phone.look(_client(10, 100, 97), time(10))
    phone.look(_client(10, 200, 97), time(10, 3))
    told = phone.look(_client(10, 100, 97), time(10, 6), daily=lambda _l: [])
    assert [t for t in told if "PLAN NOT READ" in t and "still £97.00" in t], told
    after = phone.look(_client(10, 100, 97), time(10, 9))
    assert [t for t in after if "CHECKED AGAIN" in t], after


def test_each_take_profit_is_called_once_and_never_again_when_the_price_slips_back(
    tmp_path: Path,
) -> None:
    phone = Phone(tmp_path)
    looks = ((10, 100.0, 97), (10, 103.5, 97), (7, 103.5, 100), (7, 106.5, 100), (4, 104, 103))
    said = [
        phone.look(_client(n, price, stop), time(10, 3 * i))
        for i, (n, price, stop) in enumerate(looks)
    ]
    assert "sell a third, lift the stop to £100.00" in said[1][0]
    assert "TP2 £106.00" in said[2][0]  #: the next target, not the one he has sold at
    assert "sell a third, lift the stop to £103.00" in said[3][0]  #: a third more, not two
    assert not [t for t in said[4] if "sell" in t.lower()], said[4]


def _life(home: Path, unread: bool) -> list[tuple[str, str, list[str]]]:
    """ONE MADE-UP HOLDING FROM ITS BUY TO ITS LAST SALE: at each look its time, what he has done
    since the one before, and the messages. `unread`: his pending stops cannot be read after the
    first look, and at the second raise Telegram is out."""
    gap, bars_ = date(2026, 12, 21), _minutes(datetime(2026, 12, 21, 7, 0, tzinfo=UTC))
    phone, told = Phone(home), []

    def bar(day: int, clock: time, *prices: int) -> None:
        o, h, low, c = (Decimal(p) for p in prices)
        start = datetime.combine(date(2026, 12, day), clock, UTC)
        bars_.append(Timed("1m", start, o, h, low, c, 100))

    def look(
        day: int, clock: time, did: str, shares: int, price: float, stop: float | None
    ) -> None:
        at = datetime.combine(date(2026, 12, day), clock, UTC)
        seen = [b for b in bars_ if b.start < at]
        phone.day = day
        calm = _bars([100, 101] * 30, at.date())
        blind = unread and day >= gap.day
        try:
            phone.look(
                _client(shares, price, 0 if blind else stop),
                clock,
                lambda _l, stored: seen if stored == "1m" else calm,
                lambda _l: calm,
            )
        except ValueError as err:
            did += f" [the look has failed: {err}]"
        told.append((f"{at:%a %d %b %H:%M}", did, list(phone.said)))

    bar(18, time(9, 58), 100, 100, 100, 100)
    bars_.sort(key=lambda b: b.start)
    look(18, time(10), "He has bought 10 shares at £100, with no stop.", 10, 100, None)
    look(18, time(10, 30), "He has set a stop at £97.00.", 10, 100, 97)
    bar(21, time(8), 106, 110, 106, 107)
    look(21, time(8, 3), "It opens at £106 after a close of £100.", 10, 107, 97)
    look(21, time(8, 12), "He has sold 5 and moved his stop to £99.00.", 5, 107, 99)
    bar(21, time(9, 58), 112, 115, 112, 112)
    look(21, time(10), "The price has been to £115.", 5, 112, 99)
    look(21, time(10, 6), "He has moved his stop to £103.50.", 5, 112, 103.5)
    bar(21, time(13, 58), 118, 121, 118, 118)
    phone.out = unread
    look(21, time(14), "The price has been to £121.", 5, 118, 103.5)
    phone.out = False
    look(21, time(14, 6), "He has moved his stop to £108.90.", 5, 118, 108.9)
    bar(21, time(16, 29), 118, 118, 118, 118)
    bar(22, time(8), 112, 112, 108, 108)
    look(22, time(8, 3), "The price falls to £108.", 5, 108, 108.9)
    look(22, time(8, 9), "The last 5 shares are sold.", 0, 108, None)
    return told


def _heads(life: Sequence[tuple[str, str, list[str]]]) -> list[str]:
    """Each message of a life by its kind and the level of the holding's stop it names."""
    out = []
    for when, _, said in life:
        for text in [t for t in said if "T212 TABLE" not in t] or ["(nothing)"]:
            found = re.findall(r"(?:stop is|stop|stop on the rest at|set one at) (£[0-9.]+)", text)
            kind = text.split("T212 ")[-1].split(":")[0]
            out.append(f"{when[-5:]} {kind} {found[-1] if found else ''}".strip())
    return out


def test_one_holdings_whole_life_names_one_stop_at_every_moment(tmp_path: Path) -> None:
    """The words themselves are read by him; here the one stop named at each moment is held."""
    bought = ["10:00 FILL £97.00", "10:00 UNPROTECTED £97.00", "10:30 (nothing)"]
    assert _heads(_life(tmp_path / "read", unread=False)) == [
        *bought,
        "08:03 GAP UP £99.00",
        "08:12 FILL £99.00",
        "10:00 RAISE STOP £103.50",
        "10:06 (nothing)",
        "14:00 RAISE STOP £108.90",
        "14:06 (nothing)",
        "08:03 TRAIL HIT £108.90",
        "08:09 FILL",
    ]
    assert _heads(_life(tmp_path / "unread", unread=True)) == [
        *bought,
        "08:03 GAP UP £99.00",
        "08:03 DATA",
        "08:12 FILL £99.00",
        "10:00 RAISE STOP £103.50",
        "10:06 (nothing)",
        "14:00 (nothing)",  #: Telegram is out: a failed look
        "14:06 RAISE STOP £108.90",  #: sent late, with its time
        "08:03 TRAIL HIT £108.90",
        "08:03 DATA",
        "08:09 FILL",
    ]


def test_a_locked_record_of_messages_ends_no_look_and_loses_no_message(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    phone, waits = Phone(tmp_path), list[str]()

    def locked(_root: Path, _now: datetime, name: str, _text: str, _post: messenger.Post) -> None:
        waits.append(name)
        raise sqlite3.OperationalError("database is locked")

    with monkeypatch.context() as door:
        door.setattr("desk.t212_watch.messenger.send", locked)
        both = [("a", "a", "words"), ("b", "b", "words")]
        assert tell(tmp_path, both, phone._post, AT) == (0, ["b", "a"])  #: tried last, next time
        assert waits == ["a"]  #: one wait on the lock, not one for each
        keep(tmp_path / "watch_failing.csv", [("count", "9")])
        begun(tmp_path, phone._post, AT)  #: neither the alarm nor its end stops a look
        ended(tmp_path, phone._post, AT)
        with pytest.raises(ValueError, match="1 message not delivered"):  #: a failed look
            phone.look(_client(10, 100, 97), time(10, 15))
    (said,) = phone.look(_client(10, 100, 97), time(10, 18))
    assert said.startswith("SENT LATE, of Mon 21 Dec 10:15 UK, T212 FILL: TST")
