"""paper: a Door is who a conversation with the gateway is, built by each caller and passed
down, so two doors in one process never see each other's orders (R-RUNNER-258)."""

from __future__ import annotations

import io
import itertools
import re
import socket
import sys
import time
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import BinaryIO, cast

import pytest
from test_reports import LISTED, OURS

from desk import paper, placing
from desk import placing_parts as parts
from desk.broker import Disconnected
from desk.lines import LINES
from desk.listing import Listing

#: the paper lane's modules but paper itself, which alone still reads them for the data lane
PAPER_LANE = (
    "placing placing_parts conformance conformance_parts reports ended listing gateway "
    "clearance running command"
).split()


def test_two_doors_in_one_process_each_see_only_their_own_orders_and_stops_in_either_order(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    desk, run = paper.Door(paper.DESK), paper.Door(223, paper.Apart(frozenset()))
    theirs = replace(OURS, broker_id="8", client="223", contract="212969319", symbol="IITU")
    theirs = replace(theirs, ref="conf1-stop", left=Decimal(3))
    account = paper.Account((), (OURS, theirs))
    monkeypatch.setattr(paper, "dial", lambda _talk: account)
    at, own = datetime(2026, 11, 16, 8, 5, tzinfo=UTC), {222: OURS, 223: theirs}
    for order in ((desk, run, desk), (run, desk, run)):  # a run then a restop, and the reverse
        for door in order:
            broker = placing.Paper(LISTED, Path("unread"), lambda: at, door)
            listed = LISTED[own[door.client].symbol]
            assert isinstance(listed, Listing)
            held, stops = placing.on(paper.read(door), listed, door)
            assert stops == [own[door.client]] and held == 0
            assert broker.stops() == ((own[door.client].symbol, own[door.client].left),)


def test_no_paper_lane_module_reads_the_modules_client_or_apart() -> None:
    reads = re.compile(r"paper\.(CLIENT|APART)\b|from desk\.paper import .*\b(CLIENT|APART)\b")
    for name in PAPER_LANE:
        text = (Path(__file__).parents[2] / "desk" / f"{name}.py").read_text(encoding="utf-8")
        assert not reads.search(text), f"desk/{name}.py reads paper.CLIENT or paper.APART"


def test_rtvolume_ticks_are_read_as_trades_an_empty_price_skipped_and_a_refusal_named() -> None:
    """The one reader of an RTVolume entry (the keeper's) gives a trade, and none for no price."""
    when = datetime.fromtimestamp(1796763864.310, UTC)
    assert paper._trade("353.06;20;1796763864310;900;353.0;true") == (when, Decimal("353.06"), 20)
    assert paper._trade(";0E-16;1796763864400;900;353.0;true") is None
    assert paper._trade("0.00;3;1796763864500;900;353.0;true") is None
    with pytest.raises(ValueError, match="does not read"):
        paper._trade("353.06;20")
    assert not hasattr(paper, "trades")


@pytest.mark.parametrize("wire", [b"\x00\x00", b"\x00\x00\x00\x09abc"])
def test_a_gateway_hanging_up_mid_answer_is_disconnected_never_a_plain_fault(wire: bytes) -> None:
    """A wire ending inside a message's length or its body is a broken link."""
    with pytest.raises(Disconnected, match="hung up"):
        paper.receive(io.BytesIO(wire))


@pytest.mark.parametrize("code", ["1101", "1102", "2157"])
def test_a_sec_def_farm_broken_before_any_send_ends_no_step(
    code: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """Back-news before anything is sent is read past; once requests are out, Disconnected."""
    news = ("4", "2", "-1", code, "link restored", "")
    said = [("176", "t"), ("15", "1", "DU0000001"), news, ("9", "1", "41"), news]
    wire = io.BytesIO(b"".join(paper.message(*m) for m in said))
    assert paper.start(wire, lambda _: None, paper.Door(paper.DESK)) == 41
    assert f"{code}: link restored" in capsys.readouterr().err
    again = io.BytesIO(
        b"".join(paper.message(*m) for m in [*said[:4], news, ("62", "1"), ("53", "1")])
    )
    with pytest.raises(Disconnected, match=code):
        paper.converse(again, lambda _: None)
    with pytest.raises(Disconnected, match=code):
        next(parts.told(wire, ("41",), paper.Door(paper.DESK)))


def test_a_connection_the_gateway_resets_is_disconnected_never_a_plain_fault() -> None:
    """A reset, abort or broken pipe at the door is a broken link; unknown news stays plain."""

    class Link:
        """A socket that is only a context manager with a file to read."""

        def __enter__(self) -> Link:
            return self

        def __exit__(self, *_: object) -> None:
            return None

        def makefile(self, _mode: str) -> io.BytesIO:
            return io.BytesIO()

        def sendall(self, _data: bytes) -> None:
            return None

        settimeout = sendall  # takes one argument and does nothing, as the dial needs

    def talk(error: Exception) -> Callable[[object, object], None]:
        def go(_wire: object, _send: object) -> None:
            raise error

        return go

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(socket, "create_connection", lambda *_a, **_k: Link())
        for dropped in (
            ConnectionResetError(10054, "reset"),
            BrokenPipeError(),
            ConnectionAbortedError(),
        ):
            with pytest.raises(Disconnected, match="link dropped"):
                paper.dial(talk(dropped))
        with pytest.raises(ConnectionError) as plain:
            paper.dial(talk(ConnectionError("the gateway says 9999: odd")))
        assert not isinstance(plain.value, Disconnected)


def test_a_bars_question_answered_after_thirty_one_seconds_is_read_whole_and_an_account_read_still_times_out() -> (  # noqa: E501  # reason: the card names it
    None
):
    """The history farm's 30 s answer is waited for (HISTORY_SECONDS); an account read keeps
    SECONDS. Scaled down: SECONDS 0.3 s, HISTORY_SECONDS 1.5 s, a gateway silent for 0.5 s."""
    import threading

    server = socket.create_server(("127.0.0.1", 0))
    told = b"".join(
        paper.message(*m)
        for m in [("176", "t"), ("15", "1", "DU0000001"), ("9", "1", "41"), ("62", "1")]
    )

    def gateway() -> None:
        for answer in (paper.message(paper.BARS, "1", "1", "s", "0"), b""):
            link, _ = server.accept()
            with link:
                link.sendall(told)
                threading.Event().wait(0.5)
                link.sendall(answer)
                while link.recv(4096):
                    pass

    thread = threading.Thread(target=gateway, daemon=True)
    thread.start()
    port = server.getsockname()[1]
    line = LINES[0]
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(paper, "PORT", port)
        patch.setattr(paper, "SECONDS", 0.3)
        patch.setattr(paper, "HISTORY_SECONDS", 1.5)
        assert paper.bars(line, "1", "SMART", "5 mins", 300, lambda f: f) == ()
        with pytest.raises(TimeoutError, match="waited 0.3 s"):
            paper.whole()
    thread.join(5)
    server.close()


def test_a_talk_given_its_callers_overall_limit_reads_on_past_the_doors_default() -> None:
    """A stream that waits 0.05 s at each step and holds to `Slow(.., 1)` reads a byte sent at
    0.5 s, though the door's own limit (FILL_SECONDS + SECONDS, here 0.2 s) is long spent."""
    import threading

    server = socket.create_server(("127.0.0.1", 0))

    def gateway() -> None:
        link, _ = server.accept()
        with link:
            threading.Event().wait(0.5)
            link.sendall(b"x")
            while link.recv(4096):
                pass

    def stream(wire: BinaryIO, _send: paper.Send) -> bytes:
        while time.monotonic() - began < 0.9:  # a spent limit would spin here, never read
            try:
                return wire.read(1)
            except TimeoutError:
                continue
        return b""

    thread = threading.Thread(target=gateway, daemon=True)
    thread.start()
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(paper, "PORT", server.getsockname()[1])
        patch.setattr(paper, "SECONDS", 0.1)
        patch.setattr(paper, "FILL_SECONDS", 0.1)
        began = time.monotonic()
        assert paper.dial(paper.Slow(stream, 1), 0.05) == b"x"
    thread.join(5)
    server.close()


def test_a_read_that_timed_out_is_asked_again_and_gives_the_whole_message() -> None:
    """Half a message, a silence past the step, then the rest: the first read times out, the
    next gives the whole message (a makefile reader raised OSError for ever after)."""
    mine, theirs = socket.socketpair()
    with mine, theirs:
        wire = paper._Deadline(mine, 0.2, 10.0)
        told = paper.message("4", "2", "-1", "2104", "farm ok")
        theirs.sendall(told[:3])
        with pytest.raises(TimeoutError):
            paper.receive(cast(BinaryIO, wire))
        theirs.sendall(told[3:9])  # past the length, short of the body
        with pytest.raises(TimeoutError):
            paper.receive(cast(BinaryIO, wire))
        theirs.sendall(told[9:] + told)
        assert paper.receive(cast(BinaryIO, wire)) == paper.receive(cast(BinaryIO, wire))


def test_a_spent_overall_limit_is_told_apart_from_a_steps_silence() -> None:
    """A step's silence is a plain TimeoutError; once the whole limit is gone, `Spent`."""
    mine, theirs = socket.socketpair()
    with mine, theirs:
        wire = paper._Deadline(mine, 0.05, 0.3)
        with pytest.raises(TimeoutError) as quiet:
            wire.read(4)
        assert not isinstance(quiet.value, paper.Spent)
        time.sleep(0.3)
        with pytest.raises(paper.Spent, match="0.3 s"):
            wire.read(4)


def test_a_bars_answer_trickled_byte_by_byte_ends_at_its_one_deadline() -> None:
    """One bars message's body a byte every 0.1 s: it ends at its 0.6 s."""
    import threading

    server = socket.create_server(("127.0.0.1", 0))
    told = b"".join(
        paper.message(*m) for m in [("176", "t"), ("15", "1", "DU0000001"), ("9", "1", "41")]
    )

    def gateway() -> None:
        link, _ = server.accept()
        with link:
            link.sendall(told)
            try:
                for byte in paper.message(paper.BARS, "1", "1", "s", "0", "x" * 400):
                    threading.Event().wait(0.1)
                    link.sendall(bytes([byte]))
            except OSError:  # the desk hung up, as it should
                return

    thread = threading.Thread(target=gateway, daemon=True)
    thread.start()
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(paper, "PORT", server.getsockname()[1])
        began = time.monotonic()  # clock: ends a hang
        with pytest.raises(TimeoutError, match=LINES[0].symbol):
            paper.bars(LINES[0], "1", "SMART", "5 mins", 300, lambda f: f, within=0.6)
        assert time.monotonic() - began < 20  # clock: ends a hang
    thread.join(5)
    server.close()


def test_every_gateway_code_in_the_answer_table_replays_to_its_one_typed_answer() -> None:
    link = {"1100", "1101", "1102", "2110", "2157"}
    for code, kind in paper.ANSWERS.items():
        tape = paper.message("4", "2", "-1", code, "the gateway's words")
        fields = paper.receive(io.BytesIO(tape))
        if kind in (paper.Kind.FEED, paper.Kind.CANCELLED):
            assert paper.other(fields) == paper.NEWS
        elif code in link:
            with pytest.raises(Disconnected, match=code):
                paper.other(fields)
            if kind is paper.Kind.LINK_BACK:  # nothing sent yet: nothing is unknown
                assert paper.other(fields, sent=False) == paper.NEWS
            else:
                with pytest.raises(Disconnected):
                    paper.other(fields, sent=False)
        else:  # no listing, no data, refused: a named refusal that is no link fault
            with pytest.raises(ConnectionError, match=f"{code}.*{re.escape(kind.value)}") as got:
                paper.other(fields)
            assert not isinstance(got.value, Disconnected)
    assert link == paper.LINK
    with pytest.raises(ConnectionError, match="9999.*the desk's table lacks"):
        paper.other(paper.receive(io.BytesIO(paper.message("4", "2", "-1", "9999", "new"))))


def test_a_bars_question_the_gateway_trickles_news_into_ends_at_its_one_deadline() -> None:
    """News every 0.1 s, never the bars: the question ends near HISTORY_SECONDS, 0.6 s."""
    import threading

    server = socket.create_server(("127.0.0.1", 0))
    told = b"".join(
        paper.message(*m) for m in [("176", "t"), ("15", "1", "DU0000001"), ("9", "1", "41")]
    )

    def gateway() -> None:
        link, _ = server.accept()
        with link:
            link.sendall(told)
            try:
                for _ in range(300):
                    threading.Event().wait(0.1)
                    link.sendall(paper.message("4", "2", "-1", "2104", "farm ok"))
            except OSError:  # the desk hung up, as it should
                return

    thread = threading.Thread(target=gateway, daemon=True)
    thread.start()
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(paper, "PORT", server.getsockname()[1])
        patch.setattr(paper, "HISTORY_SECONDS", 0.6)
        began = time.monotonic()  # clock: ends a hang
        with pytest.raises(TimeoutError):
            paper.bars(LINES[0], "1", "SMART", "5 mins", 300, lambda f: f)
        assert time.monotonic() - began < 20  # clock: ends a hang
    thread.join(5)
    server.close()


def test_an_account_read_the_gateway_trickles_news_into_ends_at_its_one_deadline() -> None:
    """Farm-OK news every 0.1 s, never the holdings' end: the account read ends at its limit."""
    import threading

    server = socket.create_server(("127.0.0.1", 0))
    told = b"".join(
        paper.message(*m) for m in [("176", "t"), ("15", "1", "DU0000001"), ("9", "1", "41")]
    )

    def gateway() -> None:
        link, _ = server.accept()
        with link:
            link.sendall(told)
            try:
                for _ in range(40):
                    threading.Event().wait(0.1)
                    link.sendall(paper.message("4", "2", "-1", "2104", "farm ok"))
            except OSError:  # the desk hung up, as it should
                return

    thread = threading.Thread(target=gateway, daemon=True)
    thread.start()
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(paper, "PORT", server.getsockname()[1])
        patch.setattr(paper, "SECONDS", 0.5)
        patch.setattr(paper, "FILL_SECONDS", 0.5)
        began = time.monotonic()  # clock: ends a hang
        with pytest.raises(TimeoutError, match="whole"):
            paper.whole()
        assert time.monotonic() - began < 20  # clock: ends a hang
    thread.join(5)
    server.close()


def test_a_gateway_that_accepts_and_never_answers_ends_the_bars_question_at_its_deadline() -> None:
    """A gateway that says nothing: the question ends at its deadline, naming the line."""
    server = socket.create_server(("127.0.0.1", 0))
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(paper, "PORT", server.getsockname()[1])
        patch.setattr(paper, "SECONDS", 0.3)
        patch.setattr(paper, "HISTORY_SECONDS", 0.5)
        began = time.monotonic()  # clock: ends a hang
        with pytest.raises(TimeoutError, match=LINES[0].symbol):
            paper.bars(LINES[0], "1", "SMART", "5 mins", 300, lambda f: f)
        assert time.monotonic() - began < 20  # clock: ends a hang
    server.close()


def test_a_bars_question_given_its_callers_limit_ends_within_it() -> None:
    """A caller with 1 s to spare is answered inside it, though the door's own wait is 120 s."""
    server = socket.create_server(("127.0.0.1", 0))
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(paper, "PORT", server.getsockname()[1])
        began = time.monotonic()  # clock: ends a hang
        with pytest.raises(TimeoutError, match=LINES[0].symbol):
            paper.bars(LINES[0], "1", "SMART", "5 mins", 300, lambda f: f, within=1)
        assert time.monotonic() - began < 20  # clock: ends a hang
    server.close()


def _serve(how: str) -> socket.socket:
    """A local gateway that greets, then stays silent, trickles farm news, or hangs up."""
    import threading

    server = socket.create_server(("127.0.0.1", 0))
    told = b"".join(
        paper.message(*m) for m in [("176", "t"), ("15", "1", "DU0000001"), ("9", "1", "41")]
    )

    def gateway() -> None:
        link, _ = server.accept()
        with link:
            link.sendall(told)
            try:
                while how == "trickle":
                    threading.Event().wait(0.02)
                    link.sendall(paper.message("4", "2", "-1", "2104", "farm ok"))
                while how == "silent" and link.recv(4096):
                    pass
            except OSError:  # the desk hung up, as it should
                return

    threading.Thread(target=gateway, daemon=True).start()
    return server


def _held(wire: BinaryIO, send: paper.Send) -> None:
    """A stream that waits out a step's silence and gives up only when the limit is spent."""
    paper.start(wire, send)
    while True:
        try:
            paper.other(paper.receive(wire))
        except paper.Spent:
            raise
        except TimeoutError:
            continue


def test_every_ending_of_a_conversation_reaches_its_caller_as_itself_through_every_door() -> None:
    """A real local gateway silent, trickling news, or hanging up, met through a plain talk, a
    bars question and a held stream: each caller sees its own limit in the words and its own
    kind of ending (a silent step, the spent limit `Spent`, a close `Disconnected`)."""
    line = LINES[0]
    doors: dict[str, Callable[[], object]] = {
        "plain": paper.whole,
        "bars": lambda: paper.bars(line, "1", "SMART", "5 mins", 300, lambda f: f, within=0.6),
        "held": lambda: paper.dial(paper.Slow(_held, 0.8), 0.1),
    }
    limits = {"plain": "0.4 s", "bars": "0.6 s", "held": "0.8 s"}
    for how, door in itertools.product(("silent", "trickle", "close"), doors):
        server = _serve(how)
        plain = how == "silent" and door == "plain"  # its step, 0.1 s, ends before its 0.4 s
        kind = {"close": Disconnected}.get(how, TimeoutError if plain else paper.Spent)
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(paper, "PORT", server.getsockname()[1])
            patch.setattr(paper, "SECONDS", 0.1)
            patch.setattr(paper, "FILL_SECONDS", 0.3)
            began = time.monotonic()  # clock: ends a hang
            words = "hung up|dropped" if how == "close" else "waited" if plain else limits[door]
            with pytest.raises(kind, match=words) as ended:
                doors[door]()
            assert type(ended.value) is kind, (how, door)
            assert time.monotonic() - began < 20, (how, door)  # clock: ends a hang
        server.close()


def test_a_gateway_warning_the_table_lacks_is_told_and_read_past_and_any_other_still_stops(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """RB-796: an IBKR warning the table lacks is told and read past; any other code stops."""
    warnings = (
        ("2100", "API client has been unsubscribed from account data."),
        ("2109", "Order Event Warning: Attribute 'Outside Regular Trading Hours' is ignored"),
        ("399", "Warning: your order will not be placed at the exchange until 14:30 UTC"),
    )
    for code, words in warnings:
        fields = paper.receive(io.BytesIO(paper.message("4", "2", "-1", code, words)))
        assert paper.other(fields) == paper.NEWS
        assert code in capsys.readouterr().err
    for code, words in (("9999", "new"), ("399", "Order rejected")):
        with pytest.raises(ConnectionError, match=f"{code}.*the desk's table lacks"):
            paper.other(paper.receive(io.BytesIO(paper.message("4", "2", "-1", code, words))))


def test_the_shadow_desks_door_is_refused_by_name_both_ways_and_never_dials(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    dialled: list[object] = []

    def dial(*args: object, **kwargs: object) -> socket.socket:
        dialled.append((args, kwargs))
        raise ConnectionRefusedError("a shadow test dialled out")

    monkeypatch.setattr(socket, "create_connection", dial)
    shadow = paper.Door(paper.DESK, shadow=True)
    for ask in (paper.read, paper.whole):
        with pytest.raises(paper.Shadowed, match="shadow"):
            ask(shadow)
    assert dialled == []


def test_the_door_refuses_to_dial_inside_a_unit_test_and_opens_nothing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A unit test that asks the one door to dial is refused by name; no socket is attempted."""
    tried: list[object] = []

    def record(*args: object) -> None:
        tried.append(args)
        raise ConnectionRefusedError("planted: nothing listens")

    monkeypatch.setattr(socket.socket, "connect", record)
    with pytest.raises(RuntimeError, match="unit tests never dial"):
        paper.dial(lambda _wire, _send: None)
    assert tried == []


@pytest.mark.parametrize(
    "to", [("127.0.0.1", 4002), ("127.0.0.1", 7497), ("192.0.2.1", 4002), ("192.0.2.1", 50000)]
)
def test_a_planted_unit_test_that_dials_is_refused(to: tuple[str, int]) -> None:
    """RB-629. A datagram socket's connect sends nothing, so the planted dial is harmless."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as planted:
        for dial in (planted.connect, planted.connect_ex):
            with pytest.raises(RuntimeError, match="a unit test may not dial"):
                dial(to)


def test_a_child_of_a_test_that_never_imports_pytest_is_refused_the_door_too(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A process a test starts has pytest's variable and not its module; nothing is opened."""
    tried: list[object] = []

    def record(*args: object) -> None:
        tried.append(args)
        raise ConnectionRefusedError("planted: nothing listens")

    monkeypatch.setattr(socket.socket, "connect", record)
    monkeypatch.delitem(sys.modules, "pytest")
    with pytest.raises(RuntimeError, match="unit tests never dial"):
        paper.dial(lambda _wire, _send: None)
    assert tried == []
