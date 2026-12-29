"""RB-1181 (O901, 29 December 2026): a US share the desk does not poll is priced by the broker
and stored as the broker's, and a day the archive has to fill keeps the broker's words. The real
history reader runs end to end; only the socket to the paper gateway is played."""

from __future__ import annotations

import json
import socket
import struct
from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import backfill, bars, fallbacks, history, keeper, paper
from desk.lines import POLLED_LINES, Line
from desk.store import Answer, Bar, Refused

SHARE = Line("KO", "US", "USD", 1)  #: a research share: not one of the lines the desk polls
LONDON = Line("ZZTOP", "LSE", "GBP", 1)  #: another, that the broker prices in pence
GARBLED = "QQZZ"  #: a symbol whose listing the gateway sends in a shape the desk cannot read
DAY = date(2026, 11, 16)
NOW = datetime(2026, 11, 17, 12, 0, tzinfo=UTC)
NONE = "No security definition has been found for the request"
OPENED = ("4|2|-1|2104|Market data farm connection is OK:eufarm", "9|1|7", "15|1|DU0000001")


def _listed(number: str, symbol: str) -> str:
    """The gateway's listing of a share: a US one priced in dollars (the shape AAPL's answer
    has), the London one in pence."""
    currency, unit, exchange = (
        ("GBP", 100, "LSE") if symbol == LONDON.symbol else ("USD", 1, "NYSE")
    )
    if symbol == GARBLED:
        return f"10|{number}|{symbol}|STK"
    return (
        f"10|{number}|{symbol}|STK||0||SMART|{currency}|{symbol}|NMS|NMS|265598|0.01||MKT,STP|"
        f"NYSE,SMART,NASDAQ|{unit}|0|COCA COLA|{exchange}||Consumer|Food|Drinks|US/Eastern|"
        "20261112:0400-20261112:2000|20261112:0930-20261112:1600|||1|ISIN|US1912161007|1|||"
        "26,4563,26||COMMON|0.0001|0.0001|40"
    )


class Gateway:
    """The paper gateway's side of one socket: each question sent is answered in its own words."""

    def __init__(self, refusing: str) -> None:
        self.told = b""
        self.refusing = refusing  #: the words it refuses a history question with, if any

    def __enter__(self) -> Gateway:
        return self

    def __exit__(self, *_: object) -> None:
        return None

    def settimeout(self, _seconds: float) -> None:
        return None

    def shutdown(self, _how: int) -> None:
        return None

    def recv(self, size: int) -> bytes:
        got, self.told = self.told[:size], self.told[size:]
        return got

    def _say(self, *messages: str) -> None:
        self.told += b"".join(paper.message(*m.split("|")) for m in messages)

    def sendall(self, data: bytes) -> None:
        if data.startswith(b"API\0"):
            self._say("176|20261117 12:00:00 Greenwich Mean Time")
            return
        asked = data[struct.calcsize(">I") :].decode().split("\0")[:-1]
        if asked[0] == str(paper.START):
            self._say(*OPENED)
        elif asked[0] == str(history.ASK):
            bar = f"{DAY:%Y%m%d}|70|71|69|70.5|1000|70.2|9"
            self._say(
                f"4|2|{asked[1]}|162|{self.refusing}"
                if self.refusing
                else f"17|{asked[1]}|a|b|1|{bar}"
            )
        elif asked[0] == "9":  # how is this line listed
            self._say(_listed(asked[2], asked[4]), f"52|1|{asked[2]}")
        elif asked[0] == "91":  # the price steps of a rule
            self._say(f"93|{asked[1]}|1|0|0.01")


def _play(monkeypatch: pytest.MonkeyPatch, refusing: str = "") -> None:
    monkeypatch.setattr(socket, "create_connection", lambda *_a, **_k: Gateway(refusing))


def _archived(_line: Line, day: date) -> tuple[Bar, ...]:
    price = Decimal("70.5")
    return (Bar(day, price, price + 1, price - 1, price, 900),)


def _asks(home: Path) -> backfill.Asks:
    return backfill.ordered(backfill._broker(home, NOW), _archived)


def test_an_unpolled_us_share_is_priced_by_the_broker_and_stored_as_the_brokers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert SHARE.symbol not in {line.symbol for line in POLLED_LINES}
    _play(monkeypatch)
    got = history.daily(NOW, tmp_path)([SHARE], DAY + timedelta(1))[SHARE]
    assert not isinstance(got, Refused), got
    assert [(b.day, b.close) for b in got] == [(DAY, Decimal("70.5"))]
    path = tmp_path / "long.db"
    wrote, named = backfill.fill(path, [(SHARE, DAY)], _asks(tmp_path), NOW.date())
    assert (wrote, named) == ([f"KO {DAY}: {bars.Source.IBKR.value}"], [])
    assert bars.by_day(path, SHARE) == {DAY: bars.Source.IBKR}
    assert not fallbacks.read(path)


def test_a_london_share_comes_in_pounds_and_one_unreadable_listing_stops_no_other(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _play(monkeypatch)
    bad = Line(GARBLED, "US", "USD", 1)
    got = history.daily(NOW, tmp_path)([SHARE, bad, LONDON], DAY + timedelta(1))
    closes = {line: a[-1].close for line, a in got.items() if not isinstance(a, Refused)}
    assert closes == {SHARE: Decimal("70.5"), LONDON: Decimal("0.705")}
    refused = got[bad]
    assert isinstance(refused, Refused) and "cannot be read" in refused.reason


def test_a_day_the_archive_fills_keeps_the_brokers_own_words(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _play(monkeypatch, refusing=NONE)
    path = tmp_path / "long.db"
    wrote, _ = backfill.fill(path, [(SHARE, DAY)], _asks(tmp_path), NOW.date())
    assert wrote == [f"KO {DAY}: {bars.Source.BACKFILL.value}"]
    kept = fallbacks.read(path)
    assert [(row["symbol"], row["day"], row["source"]) for row in kept] == [
        ("KO", str(DAY), bars.Source.BACKFILL.value)
    ]
    assert NONE in json.dumps(kept), "the broker's reason is lost"


def test_the_keepers_fallback_keeps_the_brokers_words_too(tmp_path: Path) -> None:
    def refusing(lines: Sequence[Line], _day: date) -> dict[Line, Answer]:
        return {line: Refused(NONE) for line in lines}

    def archive_bars(_line: Line, day: date) -> tuple[Bar, ...]:
        days = [day - timedelta(n) for n in range(39, 0, -1)]
        priced = [(d, Decimal(70 + d.day % 3)) for d in days if d.weekday() < 5]
        return tuple(Bar(d, p, p, p, p, 900) for d, p in priced)

    for _ in range(2):  # asked again, the same fallback is kept once
        keeper.keep(
            tmp_path,
            NOW,
            (SHARE,),
            archive_bars,
            lambda *_: (),
            lambda: 0.0,
            series=(),
            broker=refusing,
        )
    path = tmp_path / keeper.HOT
    kept = fallbacks.read(path)
    assert [row["day"] for row in kept] == [str(max(bars.by_day(path, SHARE)))]
    assert NONE in json.dumps(kept)
