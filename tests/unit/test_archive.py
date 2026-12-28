"""The free price archive: what it says is read exactly, once, on entry, or refused; its
five-minute bars too, which it forgets after sixty days (DAT-11)."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from email.message import Message
from http.client import IncompleteRead
from io import BytesIO
from pathlib import Path
from urllib.error import HTTPError, URLError

import pytest

from desk import archive, lines, venues
from desk.bars import Five
from desk.lines import TAG, Line
from desk.store import Bar, Refused
from lab import universe

US, UK = Line("AAA", "US", "USD", 1), Line("BBB", "LSE", "GBP", 1)


@pytest.fixture(autouse=True)
def _no_home(monkeypatch: pytest.MonkeyPatch) -> None:
    """No test keeps raw answers in a real home unless it names one."""
    monkeypatch.delenv("KESTREL2_DATA", raising=False)


Row = tuple[str, str | None, str, str, str, int]
ROWS: tuple[Row, ...] = (
    ("2025-11-13T14:30", "187.4300079345703", "189.1", "186.5", "188.25", 51_000),
    ("2025-11-14T14:30", "188.0", "190.75", "187.5", "190.5", 48_000),
)


PRICES = ("open", "high", "low", "close")
MARK = datetime(2025, 11, 14, 14, 30, tzinfo=UTC)  #: when the second of ROWS starts


def _five(start: datetime, row: Row) -> Five:
    open_, high, low, close = (Decimal(str(price)) for price in row[1:5])
    return Five(start, open_, high, low, close, row[5])


FIVES = (_five(MARK - timedelta(1), ROWS[0]), _five(MARK, ROWS[1]))


def _stamp(moment: str) -> int:
    return int(datetime.fromisoformat(moment).replace(tzinfo=UTC).timestamp())


def _payload(
    rows: tuple[Row, ...] = ROWS,
    currency: str = "USD",
    symbol: str = "AAA",
    span: str = "1d",
    traded: str = "2025-11-14T21:00:01",
) -> bytes:
    """The archive's own shape, with every number written as the text it sends: the bars, their
    span, the line's last trade, and the close of the session of 14 November 2025."""
    stamps = [_stamp(r[0]) for r in rows]
    quote = ", ".join(
        f'"{key}": [{", ".join("null" if r[n] is None else str(r[n]) for r in rows)}]'
        for n, key in enumerate(("open", "high", "low", "close", "volume"), 1)
    )
    close = f'"currentTradingPeriod": {{"regular": {{"end": {_stamp("2025-11-14T21:00")}}}}}'
    said = f'"dataGranularity": "{span}", "regularMarketTime": {_stamp(traded)}, {close}'
    meta = f'"meta": {{"symbol": "{symbol}", "currency": "{currency}", {said}}}'
    result = f'{meta}, "timestamp": {stamps}'
    indicators = f'"indicators": {{"quote": [{{{quote}}}]}}'
    return f'{{"chart": {{"error": null, "result": [{{{result}, {indicators}}}]}}}}'.encode()


def test_bars_are_read_exactly_and_dated_by_their_session() -> None:
    assert archive.parse(US, _payload()) == (
        Bar(
            date(2025, 11, 13),
            Decimal("187.4300079345703"),
            Decimal("189.1"),
            Decimal("186.5"),
            Decimal("188.25"),
            51_000,
        ),
        Bar(
            date(2025, 11, 14),
            Decimal("188.0"),
            Decimal("190.75"),
            Decimal("187.5"),
            Decimal("190.5"),
            48_000,
        ),
    )


def test_a_line_priced_in_pence_enters_in_pounds() -> None:
    bars = archive.parse(UK, _payload(currency="GBp", symbol="BBB.L"))
    assert bars[1].close == Decimal("1.905") and bars[0].open == Decimal("1.874300079345703")


def test_a_day_the_archive_gives_without_a_full_bar_has_no_bar() -> None:
    rows = (("2025-11-12T14:30", None, "189.1", "186.5", "188.25", 0), *ROWS)
    assert [b.day for b in archive.parse(US, _payload(rows))] == [
        date(2025, 11, 13),
        date(2025, 11, 14),
    ]


def test_a_line_the_archive_holds_no_history_for_has_no_bars() -> None:
    assert archive.parse(US, _payload(rows=())) == ()


@pytest.mark.parametrize(
    "payload",
    [
        _payload(currency="EUR"),
        _payload(currency="GBp"),
        _payload(symbol="AAA.L"),
        _payload((("2025-11-13T14:30", "1", "1", "1", "1", "1.5"),)),  # type: ignore[arg-type]
        b'{"chart": {"result": null, "error": {"code": "Not Found"}}}',
        _payload(span="5m"),
    ],
    ids=["currency", "pence for a dollar line", "another line", "part of a share", "none", "5m"],
)
def test_an_answer_about_anything_else_is_refused_naming_the_line(payload: bytes) -> None:
    with pytest.raises(ValueError, match="AAA"):
        archive.parse(US, payload)


def test_the_archive_is_asked_for_nothing_on_or_after_the_day() -> None:
    address = archive.address(UK, date(2025, 11, 17))
    assert "/BBB.L?" in address
    assert f"period2={int(datetime(2025, 11, 17, tzinfo=UTC).timestamp())}&" in address
    assert f"period1={int(datetime(2000, 1, 1, tzinfo=UTC).timestamp())}&" in address
    assert archive.SINCE.year in venues.SESSION_YEARS  # the history asked for, the calendar knows


def test_a_london_line_priced_in_pounds_is_read_as_given_on_its_summer_session() -> None:
    rows: tuple[Row, ...] = (("2025-06-13T07:00", "1.5", "1.75", "1.25", "1.5", 900),)
    assert archive.parse(UK, _payload(rows, "GBP", "BBB.L")) == (
        Bar(
            date(2025, 6, 13), Decimal("1.5"), Decimal("1.75"), Decimal("1.25"), Decimal("1.5"), 900
        ),
    )


def test_a_price_that_is_not_a_number_enters_as_one_the_store_refuses() -> None:
    rows: tuple[Row, ...] = (("2025-11-13T14:30", "NaN", "Infinity", "1", "1", 9),)
    bar = archive.parse(US, _payload(rows))[0]
    assert not bar.open.is_finite() and not bar.high.is_finite()


def test_a_line_the_archive_refuses_is_refused_alone_and_the_others_carry_on() -> None:
    other, cut, late, junk = (Line(s, "US", "USD", 1) for s in ("CCC", "DDD", "EEE", "FFF"))
    gone = {US: URLError("HTTP Error 404"), cut: IncompleteRead(b"{"), late: TimeoutError()}
    gone[junk] = json.JSONDecodeError("Expecting value", "<html>", 0)  # a garbled answer

    def ask(line: Line, _: date) -> tuple[Bar, ...]:
        if line in gone:
            raise gone[line]
        return archive.parse(line, _payload(symbol=line.symbol))

    assert archive.gather((US, UK, other, cut, late, junk), date(2025, 11, 17), ask) == {
        US: Refused("URLError: <urlopen error HTTP Error 404>"),
        UK: Refused("Holds: BBB: the archive answered about BBB", holds_none=True),
        other: archive.parse(other, _payload(symbol="CCC")),
        cut: Refused("IncompleteRead: IncompleteRead(1 bytes read)"),
        late: Refused("TimeoutError: "),
        junk: Refused("JSONDecodeError: Expecting value: line 1 column 1 (char 0)"),
    }
    with pytest.raises(KeyError, match="chart"):  # a shape the desk does not know: stop all
        archive.gather((US,), date(2025, 11, 17), lambda line, _: archive.parse(line, b"{}"))


def test_five_minute_bars_are_read_exactly_once_each_has_ended() -> None:
    """The archive's answer in a session: a five minutes with no trade, the bar still forming,
    and last the price of the moment, dated at the last trade."""
    forming: Row = ("2025-11-14T14:40", "190.5", "191", "190", "190.75", 7)
    rows = (*ROWS, ("2025-11-14T14:35", None, "1", "1", "1", 0), forming)
    quote: Row = ("2025-11-14T14:42:10", "9", "9", "9", "9", 0)
    during = _payload((*rows, quote), span="5m", traded="2025-11-14T14:42:10")
    ended = (*FIVES, _five(MARK + timedelta(minutes=10), forming))
    for seconds, read in ((899, FIVES), (900, ended), (86_400, ended)):
        assert archive.parse_five(US, during, MARK + timedelta(seconds=seconds)) == read
    with pytest.raises(ValueError, match="not a five-minute mark"):  # dated at no last trade
        archive.parse_five(US, _payload((*rows, quote), span="5m"), MARK + timedelta(1))
    after = _payload((*ROWS, ("2025-11-14T21:00", "9", "9", "9", "9", 0)), span="5m")
    assert archive.parse_five(US, after, MARK + timedelta(1)) == FIVES  # the price at the close
    pence = archive.parse_five(UK, _payload(currency="GBp", symbol="BBB.L", span="5m"), MARK)
    assert pence == (replace(FIVES[0], **{k: getattr(FIVES[0], k) / 100 for k in PRICES}),)
    with pytest.raises(ValueError, match="AAA: the archive answered in bars of 1d, not 5m"):
        archive.parse_five(US, _payload(), MARK)


def test_five_minute_bars_are_asked_for_as_far_back_as_the_archive_keeps_them() -> None:
    address = archive.address_five(UK, MARK)
    first, end = (int((MARK - timedelta(days)).timestamp()) for days in (59, 0))
    assert address.endswith(f"/BBB.L?period1={first}&period2={end}&interval=5m")
    week = int((MARK - timedelta(7)).timestamp())  # or a shorter time back, as a round asks
    assert f"?period1={week}&period2={end}&" in archive.address_five(UK, MARK, timedelta(7))
    with pytest.raises(TypeError, match="offset-naive"):
        archive.address_five(UK, MARK.replace(tzinfo=None))


def test_the_pound_stamped_at_londons_summer_midnight_is_dated_by_the_day_it_opens() -> None:
    """G7: 00:00 in London is 23:00 UTC of the evening before in summer, and 00:00 in winter."""
    rows: tuple[Row, ...] = (
        ("2025-06-12T23:00", "1.35", "1.36", "1.34", "1.355", 0),
        ("2025-12-12T00:00", "1.33", "1.34", "1.32", "1.335", 0),
    )
    fx = Line("GBPUSD=X", "US", "USD", 1)
    days = [bar.day for bar in archive.parse(fx, _payload(rows, "USD", "GBPUSD=X"))]
    assert days == [date(2025, 6, 13), date(2025, 12, 12)]


def test_a_kept_answer_is_read_instead_of_asked_again_and_a_refused_one_is_not_kept(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("KESTREL2_DATA", raising=False)
    asked: list[str] = []

    def ask(address: str) -> bytes:
        asked.append(address)
        return _payload()

    monkeypatch.setattr(archive, "_ask", ask)
    day = date(2025, 11, 15)
    first = archive.fetch(US, day, tmp_path)
    assert archive.fetch(US, day, tmp_path) == first == archive.fetch(US, day)
    assert len(asked) == 2  # the kept answer served the second asking; the homeless one asked
    assert (tmp_path / "archive" / "2025-11-15" / "AAA").read_bytes() == _payload()
    monkeypatch.setattr(archive, "_ask", lambda _a: _payload(symbol="ZZZ"))
    with pytest.raises(ValueError, match="ZZZ"):
        archive.fetch(UK, day, tmp_path)
    assert not (tmp_path / "archive" / "2025-11-15" / "BBB.L").exists()


def test_an_adjusted_twin_is_asked_by_its_series_name_and_read_with_adjusted_prices() -> None:
    twin = replace(US, symbol=US.symbol + TAG, adjusted=True)
    assert archive.address(twin, date(2025, 11, 15)) == archive.address(US, date(2025, 11, 15))
    answer = json.loads(_payload(symbol="AAA"))
    quote = answer["chart"]["result"][0]["indicators"]
    with pytest.raises(ValueError, match=r"AAA-ADJUSTED: the archive gave no adjusted close"):
        archive.parse(twin, json.dumps(answer).encode())
    quote["adjclose"] = [{"adjclose": [94.125, 95.25]}]  # half the close: a dividend's worth
    bars = archive.parse(twin, json.dumps(answer).encode())
    assert (bars[1].open, bars[1].high, bars[1].low, bars[1].close, bars[1].volume) == (
        Decimal("94.0"),
        Decimal("95.375"),
        Decimal("93.75"),
        Decimal("95.25"),
        48_000,
    )
    assert archive.parse(US, json.dumps(answer).encode())[1].close == Decimal("190.5")


def _fail(refusal: Exception) -> Callable[[str, Callable[[], float]], bytes]:
    def once(_address: str, _left: Callable[[], float]) -> bytes:
        raise refusal

    return once


def test_an_ask_whose_answer_trickles_or_whose_waits_run_long_ends_at_one_limit_naming_the_line(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("KESTREL2_DATA", raising=False)
    now = [0.0]
    monkeypatch.setattr("time.sleep", lambda seconds: now.__setitem__(0, now[0] + seconds))
    clock = lambda: now[0]  # noqa: E731

    class Trickle:
        def __enter__(self) -> Trickle:
            return self

        def __exit__(self, *_: object) -> None:
            return None

        def read1(self, _size: int) -> bytes:
            now[0] += 20  # a byte every twenty seconds: no one read is slow enough to time out
            return b"x"

    monkeypatch.setattr(archive, "urlopen", lambda _request, **_kw: Trickle())
    with pytest.raises(archive.Refusing, match=rf"AAA: no answer within {archive.ASK_LIMIT} s"):
        archive._ask(archive.address(US, date(2025, 11, 17)), clock)  # noqa: SLF001
    assert now[0] <= archive.ASK_LIMIT + 20
    now[0] = 0.0
    monkeypatch.setattr(archive, "_once", _fail(URLError("down")))
    with pytest.raises(archive.Refusing, match="BBB.L: no answer within"):
        archive._ask(archive.address(UK, date(2025, 11, 17)), clock)  # noqa: SLF001
    assert now[0] < archive.ASK_LIMIT  # the 120 s back-off was never waited


def test_a_refusing_archive_is_backed_off_from_and_told_in_archive_json(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("KESTREL2_DATA", str(tmp_path))
    waits: list[float] = []
    monkeypatch.setattr("time.sleep", waits.append)
    told = Message()
    told["Retry-After"] = "9"
    turned = [HTTPError("u", 429, "slow", told, None), URLError("down")]

    def once(_address: str, _left: Callable[[], float]) -> bytes:
        if turned:
            raise turned.pop(0)
        return b"{}"

    monkeypatch.setattr(archive, "_once", once)
    state = tmp_path / "archive.json"
    assert archive._ask("x") == b"{}"  # noqa: SLF001
    assert json.loads(state.read_text("utf-8")) == {"refusing_since": None}
    assert waits == [1.0, 9, 1.0, 30, 1.0]  # the pace, the back-off (or Retry-After) between
    monkeypatch.setattr(archive, "_once", _fail(URLError("down")))
    with pytest.raises(URLError):
        archive._ask("x")  # noqa: SLF001
    since = json.loads(state.read_text("utf-8"))["refusing_since"]
    assert since
    with pytest.raises(URLError):
        archive._ask("x")  # noqa: SLF001
    assert json.loads(state.read_text("utf-8"))["refusing_since"] == since  # kept while it lasts
    monkeypatch.setattr(archive, "_once", _fail(HTTPError("u", 404, "", Message(), None)))
    with pytest.raises(HTTPError):
        archive._ask("x")  # noqa: SLF001
    began = datetime.fromisoformat(since)
    assert archive.alert(tmp_path, began + timedelta(hours=5, minutes=59)) is None
    assert since in str(archive.alert(tmp_path, began + timedelta(hours=6)))
    state.write_text('{"refusing_since": null}', "utf-8")
    assert archive.alert(tmp_path, began + timedelta(days=1)) is None
    assert archive.alert(tmp_path / "none", began) is None


def test_a_five_minute_answer_is_kept_raw_when_given_a_home_and_a_refused_one_is_not(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    asked: list[str] = []

    def ask(address: str) -> bytes:
        asked.append(address)
        return _payload(span="5m")

    monkeypatch.setattr(archive, "_ask", ask)
    now = MARK + timedelta(hours=7)
    monkeypatch.setenv("KESTREL2_DATA", str(tmp_path))  # the folder it names is the home
    first = archive.fetch_five(US, now)
    assert archive.fetch_five(US, now) == first
    assert len(asked) == 1  # the kept answer served the second asking
    assert next((tmp_path / "archive" / "five").rglob("AAA-59d")).read_bytes() == _payload(
        span="5m"
    )
    monkeypatch.setattr(
        archive, "_ask", lambda _a: _payload(span="1d", symbol="BBB.L", currency="GBp")
    )
    with pytest.raises(ValueError, match="bars of 1d"):
        archive.fetch_five(UK, now, home=tmp_path)
    assert not list((tmp_path / "archive" / "five").rglob("BBB.L*"))


def test_once_the_archive_refuses_the_rest_of_the_round_is_not_asked(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("KESTREL2_DATA", raising=False)
    monkeypatch.setattr("time.sleep", lambda _s: None)
    monkeypatch.setattr(archive, "_once", _fail(URLError("down")))
    asked: list[Line] = []

    def ask(line: Line, _: date) -> bytes:
        asked.append(line)
        return archive._ask("x")  # noqa: SLF001

    answers = archive.gather((US, UK, Line("CCC", "US", "USD", 1)), date(2025, 11, 17), ask)
    assert asked == [US]
    assert all(isinstance(a, Refused) and "Refusing" in a.reason for a in answers.values())


def test_the_archive_pull_answers_one_minute_cells_from_the_seven_days_it_keeps(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    asked: list[str] = []
    minutes = (
        ("2025-11-14T14:30", "1.0", "2.0", "0.5", "1.5", 9),
        ("2025-11-14T14:31", "1.5", "2.5", "1.0", "2.0", 7),
    )

    def answer(url: str) -> bytes:
        asked.append(url)
        return _payload(minutes, span="1m")

    monkeypatch.setattr(archive, "_ask", answer)
    now = MARK + timedelta(hours=1)
    got = archive.five_pull(now)(US, "1m")
    assert not isinstance(got, Refused), got
    assert [(b.span, b.start) for b in got] == [  # type: ignore[union-attr]
        ("1m", MARK),
        ("1m", MARK + timedelta(minutes=1)),
    ]
    week = int((now - timedelta(days=7)).timestamp())
    assert "interval=1m" in asked[0] and f"period1={week}&" in asked[0]


def test_the_archive_pull_answers_intraday_cells_of_five_minutes_to_an_hour_only(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(archive, "fetch_five", lambda _line, _now: FIVES)
    asked: list[str] = []

    def answer(url: str) -> bytes:
        asked.append(url)
        return _payload(span="15m")

    monkeypatch.setattr(archive, "_ask", answer)
    pull = archive.five_pull(MARK + timedelta(hours=1))
    assert pull(US, "5m") == FIVES
    got = pull(US, "15m")
    assert [b.span for b in got] == ["15m", "15m"] and "interval=15m" in asked[0]  # type: ignore[union-attr]
    asked.clear()
    hour = (("2025-11-14T09:00", "1.0", "2.0", "0.5", "1.5", 9),)

    def hourly_answer(url: str) -> bytes:
        asked.append(url)
        return _payload(hour, "GBP", "BBB.L", "1h")

    monkeypatch.setattr(archive, "_ask", hourly_answer)
    hourly = pull(UK, "1h")
    assert not isinstance(hourly, Refused) and "interval=1h" in asked[0]
    # the archive starts a US hour at the half hour: refused with its reason, never written askew
    monkeypatch.setattr(archive, "_ask", lambda _url: _payload(span="1h"))
    askew = pull(US, "1h")
    assert isinstance(askew, Refused) and "not a 1h mark" in askew.reason
    assert isinstance(pull(US, "4h"), Refused)


def test_whether_a_lines_prices_take_in_dividends_is_recorded_on_it_never_read_from_its_name() -> (
    None
):
    answer = json.loads(_payload(symbol="AAA"))
    answer["chart"]["result"][0]["indicators"]["adjclose"] = [{"adjclose": [94.125, 95.25]}]
    payload = json.dumps(answer).encode()
    named = replace(US, symbol=US.symbol + TAG)  # only its name says dividends are in
    assert archive.parse(named, payload)[1].close == Decimal("190.5")
    assert archive.parse(replace(named, adjusted=True), payload)[1].close == Decimal("95.25")
    assert all(line.adjusted for line in (*lines.ADJUSTED, *universe.FUNDS_ADJUSTED))


MINUTE_MARK = datetime(2025, 11, 14, 14, 30, tzinfo=UTC)


def _minutes_payload(span: str) -> bytes:
    """The archive's own shape: two one-minute bars of 14 November 2025, in the span said."""
    stamps = [int((MINUTE_MARK + timedelta(minutes=n)).timestamp()) for n in range(2)]
    close = int(datetime(2025, 11, 14, 21, 0, tzinfo=UTC).timestamp())
    return (
        '{"chart": {"error": null, "result": [{"meta": {"symbol": "AAA", "currency": "USD", '
        f'"dataGranularity": "{span}", "regularMarketTime": {close + 1}, '
        f'"currentTradingPeriod": {{"regular": {{"end": {close}}}}}}}, "timestamp": {stamps}, '
        '"indicators": {"quote": [{"open": [1.0, 1.5], "high": [2.0, 2.5], '
        '"low": [0.5, 1.0], "close": [1.5, 2.0], "volume": [9, 7]}]}}]}}'
    ).encode()


def test_a_one_minute_answer_is_kept_raw_and_read_instead_of_asked_again_and_a_refused_one_is_not(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    asked: list[str] = []
    said = {"span": "1m"}

    def ask(address: str) -> bytes:
        asked.append(address)
        return _minutes_payload(said["span"])

    monkeypatch.setattr(archive, "_ask", ask)
    monkeypatch.setenv("KESTREL2_DATA", str(tmp_path))  # the folder it names is the home
    now = MINUTE_MARK + timedelta(hours=1)
    first = archive.fetch_timed(US, now, "1m")
    assert len(first) == 2
    assert archive.fetch_timed(US, now, "1m") == first
    assert len(asked) == 1  # the kept answer served the second asking
    kept = [p for p in (tmp_path / "archive").rglob("AAA*") if p.is_file()]
    assert [p.read_bytes() for p in kept] == [_minutes_payload("1m")]
    said["span"] = "1d"
    later = now + timedelta(minutes=5)
    for _ in range(2):
        with pytest.raises(ValueError, match="bars of 1d"):
            archive.fetch_timed(US, later, "1m")
    assert len(asked) == 3  # a refused answer was never kept, so it was asked again
    assert len([p for p in (tmp_path / "archive").rglob("AAA*") if p.is_file()]) == 1


def test_a_company_the_archive_calls_delisted_is_held_by_none_and_a_bare_404_stays_the_links(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("time.sleep", lambda _s: None)
    gone, bare = Line("SKY", "LSE", "GBP", 1), Line("ZZZ", "LSE", "GBP", 1)
    said = (
        b'{"chart":{"result":null,"error":{"code":"Not Found",'
        b'"description":"No data found, symbol may be delisted"}}}'
    )

    def once(address: str, _left: Callable[[], float]) -> bytes:
        body = said if "SKY.L" in address else b"<html>not found</html>"
        raise HTTPError(address, 404, "Not Found", Message(), BytesIO(body))

    monkeypatch.setattr(archive, "_once", once)
    found = archive.gather((gone, bare), date(2026, 12, 27), archive.fetch)
    assert isinstance(found[gone], Refused) and found[gone].holds_none  # a vanished company
    assert "SKY" in found[gone].reason and "delisted" in found[gone].reason
    assert isinstance(found[bare], Refused) and not found[bare].holds_none  # the link's fault
