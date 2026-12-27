"""How far back the free prices go (RB-1035): each of two planted sources answers its first day
and is kept with its date, a series with none is named, and no whole history is fetched."""

from __future__ import annotations

import io
import json
from datetime import UTC, date, datetime, timedelta
from email.message import Message
from pathlib import Path
from urllib.error import HTTPError

import pytest

from desk import archive, paper
from lab import depth

NOW = datetime(2026, 12, 27, 12, 0, tzinfo=UTC)  # a Sunday: no desk round runs
EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
FEEDS = ("9|1|7", "15|1|DU0000001")
NO_LINE = "4|2|9001|200|No security definition has been found for the request"
#: first days planted at the broker: DAX from 2003, its one-minute bars not so far; SPY 1993
BROKER = {"DAX": date(2003, 1, 2), "SPY": date(1993, 1, 29)}


def _stamp(day: date) -> int:
    return int(datetime(day.year, day.month, day.day, 9, tzinfo=UTC).timestamp())


def _frame(text: str) -> bytes:
    return paper.message(*text.split("|"))


def _broker(asked: list[list[str]]) -> object:
    def dial(talk: paper.Slow[object], _seconds: float) -> object:
        wire = io.BytesIO(b"".join(map(_frame, ("176|20261227 12:00:00 GMT", *FEEDS))))

        def send(data: bytes) -> None:
            fields = data[4:].decode().split("\0")
            if fields[0] not in ("87", "20"):
                return
            asked.append(fields)
            name = fields[3]
            if name not in BROKER:
                answer = NO_LINE
            elif fields[0] == "87":
                answer = f"88|9001|{_stamp(BROKER[name])}"
            elif name == "DAX" and "1 min" in fields:
                answer = "17|9001|s|e|0"
            else:
                answer = f"17|9001|s|e|1|{_stamp(date(2021, 1, 6))}|1|1|1|1|5|1|1"
            read = wire.tell()
            wire.seek(0, io.SEEK_END)
            wire.write(_frame(answer))
            wire.seek(read)

        return talk(wire, send)

    return dial


def _archive(address: str, _left: object) -> bytes:
    name = address.split("/")[-1].split("?")[0].replace("%5E", "^").replace("%3D", "=")
    if name == "ZS=F":
        raise HTTPError(address, 404, "No data found, symbol may be delisted", Message(), None)
    query = dict(part.split("=") for part in address.split("?")[1].split("&"))
    stamps = [int(query["period1"]) + 3600] if "period1" in query else []
    meta = {
        "symbol": name,
        "dataGranularity": query["interval"],
        "firstTradeDate": _stamp(date(1987, 12, 30)),
    }
    return json.dumps(
        {"chart": {"error": None, "result": [{"meta": meta, "timestamp": stamps}]}}
    ).encode()


@pytest.fixture
def asked(monkeypatch: pytest.MonkeyPatch) -> list[list[str]]:
    sent: list[list[str]] = []
    monkeypatch.setattr(paper, "dial", _broker(sent))
    monkeypatch.setattr(archive, "_once", _archive)
    monkeypatch.setattr(archive, "PACE", 0)
    return sent


def _kept(home: Path) -> dict[tuple[str, str, str], dict[str, object]]:
    record = json.loads((home / "depth.json").read_text("utf-8"))
    assert record["asked"] == NOW.isoformat()
    return {(a["series"], a["span"], a["source"]): a for a in record["answers"]}


def test_each_first_day_is_kept_with_its_date_and_the_short_and_the_missing_are_named(
    tmp_path: Path, asked: list[list[str]], capsys: pytest.CaptureFixture[str]
) -> None:
    assert depth.main(tmp_path, NOW, lambda: NOW) == 0
    kept = _kept(tmp_path)
    daily = kept["DAX", "1d", "yahoo"]
    assert (daily["first"], daily["reaches"]) == ("1987-12-30", True)
    hourly = kept["DAX", "1h", "yahoo"]
    edge = (NOW - timedelta(days=729)).date().isoformat()
    assert (hourly["first"], hourly["reaches"]) == (edge, False)
    assert kept["DAX", "1d", "ibkr"]["first"] == "2003-01-02"
    assert kept["DAX", "5m", "ibkr"]["reaches"] is True
    assert kept["DAX", "1m", "ibkr"]["reaches"] is False
    none = kept["soybeans (future)", "1d", "yahoo"]
    assert (none["first"], none["reaches"]) == (None, False)
    assert "No data found" in str(none["said"])
    assert "No security definition" in str(kept["VIX", "1h", "ibkr"]["said"])
    out = capsys.readouterr().out
    assert "SHORT of 2021 at every source, mark its pages: DAX 1m\n" in out
    assert "soybeans (future) 1m 5m 15m 30m 1h 1d\n" in out
    assert "NOT ASKED" in out and "FRED" in out
    # one day-or-week question each: nothing is fetched whole
    assert {f[17] for f in asked if f[0] == "20"} == {"7 D"}


def test_a_desk_round_is_left_alone(
    tmp_path: Path, asked: list[list[str]], capsys: pytest.CaptureFixture[str]
) -> None:
    in_round = datetime(2026, 12, 28, 8, 5, tzinfo=UTC)  # London's opening round
    assert depth.main(tmp_path, in_round, lambda: in_round) == 1
    assert not asked and not (tmp_path / "depth.json").exists()
    assert "desk round" in capsys.readouterr().err


@pytest.mark.usefixtures("asked")
def test_a_gateway_that_is_down_is_named_and_the_archive_is_still_asked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def down(_talk: object, _seconds: float) -> object:
        raise ConnectionRefusedError("nothing listens")

    monkeypatch.setattr(paper, "dial", down)
    assert depth.main(tmp_path, NOW, lambda: NOW) == 0
    kept = _kept(tmp_path)
    assert "nothing listens" in str(kept["SPY", "1d", "ibkr"]["said"])
    assert kept["SPY", "1d", "yahoo"]["reaches"] is True
