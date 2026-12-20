"""Contract tests for desk.t212_watch: his live account watched, one Telegram for each state new
since the last look (a fill, a stop, a take-profit, an RSI or CCI past its line), none again while
it holds (his 20 Dec)."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from desk import messenger
from desk.lines import Line
from desk.store import Bar
from desk.t212 import KEY_FILE, Client, Side, keys
from desk.t212_watch import Priced, cci_of, rsi_of, watch, zones

ISIN = "IE00BK5BR626"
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


def _client(shares: int, price: int) -> Client:
    answers = {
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
        return json.dumps(answers[address.removeprefix(Side.LIVE.value)]).encode()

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
            read,
            lambda _l: calm,
            post,
            AT + timedelta(minutes=minute),
        )
        return list(said)

    first = look(10, 100, 0)
    assert len(first) == 1 and first[0].startswith("T212 FILL: TST held 10.0000 sh at £100.00")
    assert look(10, 101, 5) == []  #: nothing new: nothing told
    assert [s.split(":")[0] for s in look(15, 101, 10)] == ["T212 FILL"]  #: a second buy
    stop = look(15, 90, 15)
    assert len(stop) == 1 and stop[0].startswith("T212 STOP: TST £90.00 at or under its stop")
    assert look(15, 90, 20) == []
    spans["15m"] = _bars(range(130, 100, -1))
    told = look(15, 100, 25)
    assert sorted(t.split(":")[0] for t in told) == ["T212 CCI OVERSOLD", "T212 RSI OVERSOLD"]
    assert "TST 15m RSI 0.0, price £100.00" in " ".join(told)
    assert look(15, 100, 30) == []
    del spans["15m"]
    assert look(15, 100, 35) == []  #: cleared, not told
    spans["15m"] = _bars(range(130, 100, -1))
    assert len(look(15, 100, 40)) == 2  #: a new crossing, told again
    del spans["15m"]
    tp = look(15, 113, 42)
    assert tp == ["T212 TP3: TST £113.00: AT TP3: sell all"], tp
    assert look(0, 100, 45) == ["T212 FILL: TST no longer held"]


def test_a_refused_telegram_is_told_again_at_the_next_look(tmp_path: Path) -> None:
    def refuses(_text: str) -> int:
        raise messenger.Undelivered("refused, 502")

    calm: Sequence[Bar] = _bars([100, 101] * 30)
    watch(
        tmp_path,
        _client(10, 100),
        {ISIN: LINE},
        lambda _l, _s: calm,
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
        lambda _l, _s: calm,
        lambda _l: calm,
        post,
        later,
    )
    assert len(said) == 1 and said[0].startswith("T212 FILL: TST held 10")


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
    assert len(said) == 1 and said[0].startswith(
        "T212 FILL: TST held 10.0000 sh at £100.00, now £100.00"
    )
    assert "NOT PLANNED" in said[0]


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

    watch(tmp_path, _client(10, 100), {ISIN: LINE}, read, lambda _l: calm, post, AT)
    data = sorted(s for s in said if s.startswith("T212 DATA"))
    assert [d.split(":")[1].split()[1] for d in data] == ["15m", "1d", "1h", "4h", "5m"], data
    assert "5 bars, 20 needed" in " ".join(data) and "never held" in " ".join(data)
