"""Each line as the paper broker lists it, an unlisted line named, a price put on its step."""

from __future__ import annotations

import io
import json
import socket
import struct
import threading
import time
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import listing, paper
from desk.lines import LINES, NO_TAX, Line
from desk.listing import Listing, Unlisted

IITU, AAPL = Line("IITU", "LSE", "GBP", 1, NO_TAX), Line("AAPL", "US", "USD", 1, NO_TAX)
OPEN = (("176", "20261113 18:31:25 Greenwich Mean Time"), ("15", "1", "DU0000001"), ("9", "1", "1"))
#: Answers as the real gateway sent them on 13 November 2026, each question's number made the
#: test's, the long lists (order kinds, hours, AAPL's 27 exchanges) cut short, and AAPL's
#: exchanges turned round so that the rule where an order goes is neither first nor the rest's.
IITU_IS = (
    "10|0|IITU|STK||0||SMART|GBP|IITU|EUE2|EUE2|212969319|0.0005||MKT,STP|"
    "SMART,LSEETF,EUIBSI,TRWBUKETF|100|0|ISHARES S&P 500 IT SECTOR|LSEETF|||||MET|"
    "20261113:0900-20261113:1850|20261113:0900-20261113:1750|||1|ISIN|IE00B3WJKG14|3|||"
    "984,984,3051,984||ETF|0.0001|0.0001|1"
).split("|")
AAPL_IS = (
    "10|1|AAPL|STK||0||SMART|USD|AAPL|NMS|NMS|265598|0.01||MKT,STP|NYSE,SMART,NASDAQ|1|0|"
    "APPLE INC|NASDAQ||Technology|Computers|Computers|US/Eastern|20261112:0400-20261112:2000|"
    "20261112:0930-20261112:1600|||1|ISIN|US0378331005|1|||26,4563,26||COMMON|0.0001|"
    "0.0001|40"
).split("|")
PENCE = "93 984 5 0 0.0005 0.1 0.001 5 0.0025 10 0.005 25 0.01".split()
CENTS = "93 4563 1 0 0.01".split()
ENDS = (("52", "1", "0"), ("52", "1", "1"))
UNKNOWN = ("4", "2", "0", "200", "No security definition has been found for the request", "")
FEED = ("4", "2", "-1", "2158", "Sec-def data farm connection is OK:secdefeu", "")
RULE = [Decimal(n) for n in "0 0.0005 0.1 0.001 5 0.0025 10 0.005 25 0.01".split()]
IN_PENCE = Listing(IITU, "212969319", "LSEETF", 100, tuple(zip(RULE[::2], RULE[1::2], strict=True)))
IN_CENTS = Listing(AAPL, "265598", "NASDAQ", 1, ((Decimal(0), Decimal("0.01")),))
REST = (AAPL_IS, ENDS[1], CENTS)  #: the second line's answers, whatever the first line's were


def _frame(*messages: Sequence[str]) -> bytes:
    bodies = ("".join(f"{field}\0" for field in fields).encode() for fields in messages)
    return b"".join(struct.pack(">I", len(body)) + body for body in bodies)


def _read(*messages: Sequence[str]) -> tuple[dict[str, Listing | Unlisted], list[bytes]]:
    sent: list[bytes] = []
    wire = io.BytesIO(_frame(*OPEN, *messages))
    return listing.converse(wire, sent.append, (IITU, AAPL)), sent


def _but(fields: Sequence[str], at: int, value: str) -> list[str]:
    return [*fields[:at], value, *fields[at + 1 :]]


@pytest.mark.parametrize(
    ("london", "exchange"),
    [("LSEETF", "NASDAQ"), ("LSEETF", "ARCA"), ("LSE", "NYSE"), ("LSE", "BATS")],
)
def test_each_line_is_read_as_the_gateway_gives_it_and_only_questions_are_sent(
    london: str, exchange: str
) -> None:
    #: a fund on London's fund board or a share on its main board; a share on NYSE (O75: the
    #: research list's 255 London and 119 NYSE shares were named another thing, 28 Nov)
    listed, sent = _read(
        FEED,
        _but(IITU_IS, 20, london),
        ENDS[0],
        FEED,
        PENCE,
        _but(AAPL_IS, 20, exchange),
        ENDS[1],
        CENTS,
    )
    assert listed == {
        "IITU": replace(IN_PENCE, exchange=london),
        "AAPL": replace(IN_CENTS, exchange=exchange),
    }
    assert sent[2:] == [  # after the greeting and the start: a line, its price steps, the next
        _frame("9|8|0|0|IITU|STK||0.0|||SMART|LSEETF|GBP|||0|||".split("|")),
        _frame(("91", "984")),
        _frame("9|8|1|0|AAPL|STK||0.0|||SMART||USD|||0|||".split("|")),
        _frame(("91", "4563")),  # the steps where the order will go, not another exchange's
    ]


def test_the_request_for_idtl_carries_the_masters_exchange_currency_and_isin() -> None:
    idtl = next(line for line in LINES if line.symbol == "IDTL")
    #: the gateway's answer for it: a definition (IITU's, made IDTL's), not a refusal
    answer = _but(_but(_but(IITU_IS, 2, "IDTL"), 8, "USD"), 17, "1")
    answer[-6] = "984,984,3051,984"
    wire = io.BytesIO(_frame(*OPEN, answer, ENDS[0], PENCE))
    sent: list[bytes] = []
    listed = listing.converse(wire, sent.append, (idtl,))["IDTL"]
    assert sent[2] == _frame(
        f"9|8|0|0|IDTL|||0.0|||SMART|LSEETF|USD|||0|ISIN|{idtl.isin}|".split("|")
    )
    assert isinstance(listed, Listing) and listed.exchange == "LSEETF"


def test_a_line_asked_by_isin_is_the_listing_the_broker_answers_with_that_isin() -> None:
    idtl = next(line for line in LINES if line.symbol == "IDTL")
    sent: list[bytes] = []
    real = _but(_but(_but(IITU_IS, 2, "E20Y"), 8, "USD"), 17, "1")
    real[-6], real[32] = "984,984,3051,984", str(idtl.isin)
    wire = io.BytesIO(_frame(*OPEN, real, ENDS[0], PENCE))
    listed = listing.converse(wire, sent.append, (idtl,))["IDTL"]
    assert isinstance(listed, Listing) and listed.line == idtl and listed.contract == "212969319"
    other = _but(real, 32, "IE00B3WJKG14")
    wire = io.BytesIO(_frame(*OPEN, other, ENDS[0]))
    unlisted = listing.converse(wire, sent.append, (idtl,))["IDTL"]
    assert isinstance(unlisted, Unlisted) and "is another thing" in unlisted.reason


@pytest.mark.parametrize(
    ("known", "price", "taken"),
    [
        (IN_PENCE, "37.556", "3755"),  # pounds at the desk, whole pence at the broker
        (IN_PENCE, "1.3979", "139.7"),  # a cheaper line's finer step
        (IN_PENCE, "5", "500"),
        (IN_PENCE, "4.9999", "499.9"),  # just under a change of step
        (IN_PENCE, "7.4474", "744.5"),
        (IN_PENCE, "0.0507", "5.05"),
        (IN_CENTS, "171.519", "171.51"),
        (replace(IN_PENCE, magnifier=1), "37.556", "37.55"),  # a London line priced in pounds
    ],
)
def test_a_price_is_put_down_onto_the_brokers_step_in_the_brokers_unit(
    known: Listing, price: str, taken: str
) -> None:
    assert known.floor(Decimal(price)) == Decimal(taken)


@pytest.mark.parametrize("price", ["0.0004", "0", "-1", "Infinity", "NaN"])
def test_a_price_with_no_step_at_or_below_it_is_refused(price: str) -> None:
    with pytest.raises(ValueError, match="IITU"):
        IN_PENCE.floor(Decimal(price))


@pytest.mark.parametrize(
    ("answers", "reason"),
    [
        ((UNKNOWN,), "No security definition"),
        ((IITU_IS, _but(IITU_IS, 12, "999"), ENDS[0]), "2 contracts"),
        ((ENDS[0],), "0 contracts"),
        ((_but(IITU_IS, 20, "NASDAQ"), ENDS[0]), "on NASDAQ"),  # another venue's exchange
        ((_but(_but(IITU_IS, 8, "EUR"), 16, "AEB"), ENDS[0]), "EUR"),  # whatever its rules
        ((_but(IITU_IS, 3, "CFD"), ENDS[0]), "CFD"),
        ((_but(IITU_IS, 2, "IITV"), ENDS[0]), "IITV"),
    ],
)
def test_a_line_the_broker_does_not_list_as_the_desks_is_named_and_the_rest_carry_on(
    answers: tuple[Sequence[str], ...], reason: str
) -> None:
    listed, sent = _read(*answers, *REST)
    unlisted = listed["IITU"]
    assert isinstance(unlisted, Unlisted) and unlisted.line == IITU and reason in unlisted.reason
    assert listed["AAPL"] == IN_CENTS and len(sent) == 5  # no steps asked for a line unlisted


@pytest.mark.parametrize(
    ("messages", "error", "saying"),
    [
        ((), ConnectionError, "hung up"),
        ((IITU_IS, ENDS[0]), ConnectionError, "hung up"),
        ((_but(IITU_IS, 1, "1"),), ValueError, "does not read"),
        ((IITU_IS, ENDS[1]), ValueError, "does not read"),
        ((_but(IITU_IS, 35, IITU_IS[36])[:-1], ENDS[0], PENCE), ValueError, "shape"),  # one short
        (([*_but(IITU_IS, 37, IITU_IS[36]), ""], ENDS[0], PENCE), ValueError, "shape"),  # one over
        ((IITU_IS[:30], ENDS[0]), ValueError, "shape"),
        ((_but(IITU_IS, 36, "984,3051"), ENDS[0]), ValueError, "shape"),
        ((_but(IITU_IS, 36, ",984,3051,984"), ENDS[0]), ValueError, "shape"),
        ((_but(IITU_IS, 16, "LSE,LSEETF,EUIBSI,TRWBUKETF"), ENDS[0]), ValueError, "shape"),
        ((_but(IITU_IS, 16, "SMART,SMART,EUIBSI,TRWBUKETF"), ENDS[0]), ValueError, "shape"),
        ((_but(IITU_IS, 17, "10"), ENDS[0], PENCE), ValueError, "cannot trust"),
        ((_but(IITU_IS, 12, "0"), ENDS[0], PENCE), ValueError, "cannot trust"),
        ((_but(IITU_IS, 12, ""), ENDS[0], PENCE), ValueError, "cannot trust"),
        ((_but(IITU_IS, 12, "\u0663"), ENDS[0], PENCE), ValueError, "cannot trust"),  # no digit
        ((IITU_IS, ENDS[0], PENCE, _but(AAPL_IS, 17, "100"), ENDS[1], CENTS), ValueError, "trust"),
        ((IITU_IS, ENDS[0], _but(PENCE, 1, "3051")), ValueError, "does not read"),
        ((IITU_IS, ENDS[0], PENCE[:-1]), ValueError, "shape"),
        ((IITU_IS, ENDS[0], PENCE[:2]), ValueError, "shape"),
        ((IITU_IS, ENDS[0], "93 984 1 5 0.01".split()), ValueError, "cannot trust"),
        ((IITU_IS, ENDS[0], "93 984 2 0 0.01 0 0.02".split()), ValueError, "cannot trust"),
        ((IITU_IS, ENDS[0], "93 984 3 0 0.01 10 0.02 5 0.01".split()), ValueError, "cannot trust"),
        ((IITU_IS, ENDS[0], "93 984 2 0 0.01 5 0".split()), ValueError, "cannot trust"),
        ((IITU_IS, ENDS[0], "93 984 1 0 -0.01".split()), ValueError, "cannot trust"),
        ((IITU_IS, ENDS[0], "93 984 1 0 Infinity".split()), ValueError, "cannot trust"),
        ((IITU_IS, ENDS[0], "93 984 2 0 0.01 Infinity 1".split()), ValueError, "cannot trust"),
        ((IITU_IS, ENDS[0], "93 984 2 0 0.03 0.1 0.07".split()), ValueError, "cannot trust"),
        ((IITU_IS, ENDS[0], "93 984 0".split()), ValueError, "cannot trust"),
        ((_but(UNKNOWN, 3, "321"),), ConnectionError, "321"),
        ((UNKNOWN[:4],), ValueError, "cut short"),
        ((_but(FEED, 3, "2157"),), ConnectionError, "2157"),  # it cannot look lines up
        ((_but(UNKNOWN, 2, "1"),), ConnectionError, "200"),
        ((IITU_IS, ENDS[0], ("4", "2", "-1", "322", "no such rule", "")), ConnectionError, "322"),
        ((("15", "1", "U7654321"),), paper.NotPaper, "U7654321"),
    ],
)
def test_an_answer_the_desk_cannot_trust_stops_the_reading(
    messages: tuple[Sequence[str], ...], error: type[Exception], saying: str
) -> None:
    with pytest.raises(error, match=saying):
        _read(*messages)


@pytest.mark.parametrize(
    "messages",
    [(_but(IITU_IS, 30, "x"), ENDS[0]), (IITU_IS, ENDS[0], _but(PENCE, 2, "x"))],
)
def test_a_count_the_broker_gives_as_no_number_is_refused_as_a_shape_never_a_bare_int(
    messages: tuple[Sequence[str], ...],
) -> None:
    with pytest.raises(ValueError, match="shape the desk does not read"):
        _read(*messages)


def test_the_lines_are_asked_through_the_one_door(monkeypatch: pytest.MonkeyPatch) -> None:
    sent: list[bytes] = []
    wire = io.BytesIO(_frame(*OPEN, IITU_IS, ENDS[0], PENCE))
    monkeypatch.setattr(paper, "dial", lambda talk: talk(wire, sent.append))
    assert listing.read((IITU,)) == {"IITU": IN_PENCE} and len(sent) == 4


def test_the_broker_is_asked_once_a_day_and_a_failed_reading_keeps_nothing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    asked: list[int] = []
    answers: Iterator[Exception | dict[str, Listing | Unlisted]] = iter(
        [TimeoutError("silent"), {"IITU": IN_PENCE, "AAPL": Unlisted(AAPL, "none")}]
    )

    def read(
        lines: Iterable[Line], _door: paper.Door | None, _within: float | None
    ) -> dict[str, Listing | Unlisted]:
        asked.append(len(tuple(lines)))
        answer = next(answers)
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(listing, "read", read)
    at = datetime(2026, 11, 16, 6, 0, tzinfo=UTC)
    with pytest.raises(TimeoutError):
        listing.kept(tmp_path, at, (IITU, AAPL))
    kept = [listing.kept(tmp_path, at + timedelta(minutes=5 * n), (IITU, AAPL)) for n in range(40)]
    assert asked == [2, 2] and all(k == kept[0] for k in kept) and kept[0]["IITU"] == IN_PENCE
    assert kept[0]["AAPL"] == Unlisted(AAPL, "none")
    monkeypatch.setattr(
        listing, "read", lambda _, _door, _within: {"IITU": IN_PENCE, "AAPL": IN_CENTS}
    )
    assert listing.kept(tmp_path, at + timedelta(days=1), (IITU, AAPL))["AAPL"] == IN_CENTS
    (tmp_path / listing.KEPT / "2026-11-16.json").write_text('{"IITU": {}, "AAPL": {}}')
    with pytest.raises(ValueError, match="cannot read"):
        listing.kept(tmp_path, at, (IITU, AAPL))


def test_a_kept_listings_file_that_is_not_json_is_refused_naming_its_path(tmp_path: Path) -> None:
    at = datetime(2026, 11, 16, 6, 0, tzinfo=UTC)
    path = tmp_path / listing.KEPT / "2026-11-16.json"
    path.parent.mkdir(parents=True)
    path.write_text('{"IITU": ')
    with pytest.raises(ValueError, match="cannot read") as refused:
        listing.kept(tmp_path, at, (IITU,))
    assert str(path) in str(refused.value)


def test_one_untrusted_kept_listing_is_named_on_its_line_and_every_other_line_reads(
    tmp_path: Path,
) -> None:
    #: 10 Dec 22:39: NXT's kept row (prices 100 times the currency) ended every line's read
    at = datetime(2026, 11, 16, 6, 0, tzinfo=UTC)
    path = tmp_path / listing.KEPT / "2026-11-16.json"
    path.parent.mkdir(parents=True)
    odd = {"contract": "957975", "exchange": "NASDAQ", "magnifier": 100, "steps": [["0", "0.01"]]}
    path.write_text(json.dumps({"IITU": listing._kept_row(IN_PENCE), "AAPL": odd}))
    read = listing.kept(tmp_path, at, (IITU, AAPL))
    assert read["IITU"] == IN_PENCE
    unlisted = read["AAPL"]
    assert (
        isinstance(unlisted, Unlisted)
        and "AAPL: a listing the desk cannot trust" in unlisted.reason
    )


def test_a_job_asking_fewer_or_more_lines_asks_the_broker_only_for_those_not_kept_today(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    asked: list[list[str]] = []
    every = {"IITU": IN_PENCE, "AAPL": IN_CENTS}

    def read(
        lines: Iterable[Line], _door: paper.Door | None, _within: float | None
    ) -> dict[str, Listing | Unlisted]:
        wanted = [line.symbol for line in lines]
        asked.append(wanted)
        return {symbol: every[symbol] for symbol in wanted}

    monkeypatch.setattr(listing, "read", read)
    at = datetime(2026, 11, 16, 6, 0, tzinfo=UTC)
    assert listing.kept(tmp_path, at, (IITU, AAPL)) == every
    assert listing.kept(tmp_path, at, (AAPL,)) == {"AAPL": IN_CENTS} and asked == [["IITU", "AAPL"]]
    (tmp_path / listing.KEPT / "2026-11-16.json").unlink()
    assert listing.kept(tmp_path, at, (AAPL,)) == {"AAPL": IN_CENTS}
    assert listing.kept(tmp_path, at, (IITU, AAPL)) == every
    assert listing.kept(tmp_path, at, (AAPL, IITU)) == every and asked[1:] == [["AAPL"], ["IITU"]]


def test_a_listing_kept_beside_another_jobs_unfinished_copy_is_kept(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(listing, "read", lambda _lines, _door, _within: {"AAPL": IN_CENTS})
    other = tmp_path / listing.KEPT / "2026-11-16.tmp"
    other.mkdir(parents=True)
    at = datetime(2026, 11, 16, 6, 0, tzinfo=UTC)
    assert listing.kept(tmp_path, at, (AAPL,)) == {"AAPL": IN_CENTS}
    assert listing.kept(tmp_path, at, (AAPL,)) == {"AAPL": IN_CENTS} and other.is_dir()


@pytest.mark.parametrize(
    ("symbol", "theirs"),
    [("RR", "RR."), ("BT-A", "BT.A"), ("IITU", "IITU"), ("3LGO", "3LGO")],
)
def test_a_london_line_is_asked_and_known_by_the_brokers_own_spelling(
    symbol: str, theirs: str
) -> None:
    #: O75, 28 Nov: the broker found none of RR, BA, NG, AV, UU, TW, QQ, JD or BT-A as the
    #: archive spells them and listed all nine as RR. ... BT.A (paper 4002, client 241, 21:2x)
    line = Line(symbol, "LSE", "GBP", 1, NO_TAX)
    wire = io.BytesIO(_frame(*OPEN, _but(_but(IITU_IS, 2, theirs), 20, "LSE"), ENDS[0], PENCE))
    sent: list[bytes] = []
    listed = listing.converse(wire, sent.append, (line,))[symbol]
    assert sent[2] == _frame(f"9|8|0|0|{theirs}|STK||0.0|||SMART|LSEETF|GBP|||0|||".split("|"))
    assert isinstance(listed, Listing) and listed.line == line
    assert listing.name(line) == theirs and listing.name(AAPL) == "AAPL"


def test_a_listing_read_given_its_callers_limit_ends_within_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A gateway that accepts and never answers: a caller with 1 s is not held for 150 s."""
    with socket.socket() as server:
        server.bind(("127.0.0.1", 0))
        server.listen()
        held: list[socket.socket] = []
        thread = threading.Thread(target=lambda: held.append(server.accept()[0]), daemon=True)
        thread.start()
        monkeypatch.setattr(paper, "PORT", server.getsockname()[1])
        began = time.monotonic()
        with pytest.raises(TimeoutError):
            listing.read(LINES[:1], within=1)
        thread.join(5)
        held[0].close()
    assert time.monotonic() - began < 2
