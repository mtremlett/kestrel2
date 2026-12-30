"""ON PAPER THE PRE-FLIGHT WARNS AND STOPS NO BUYING (O848, his 27 Dec 2026: "nothing should halt
trading"). Each red is still named in the line, on the record and to his phone. At any door but
the paper one it halts as before; his halt, the kill switch and the risk gate stand on paper too."""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
import test_command as tc
from test_book import MON as OPEN
from test_book import ROOM, SIX, TUE, WEEK
from test_incubation import BAR, _In
from test_rounds_again import _a_desk

from desk import (
    audit,
    bars,
    book,
    command,
    day,
    doubt,
    halt,
    incubation,
    intraday,
    messenger,
    paper,
    quality,
    quality_due,
    restop,
    rounds,
    running,
    running_notes,
    running_say,
    strategy,
    ticket_answers,
)
from desk.broker import Pretend
from desk.halt import Blocker, Stopped
from desk.lines import YARDSTICK, Line
from desk.orders import Order, Refused, Sale
from desk.risk import Standing
from desk.store import Bar
from desk.store import Refused as Refusal

DOUBT = doubt.DOUBTED.format(tc.MON.date())
NAMES = (
    command.QUALITY,
    command.PHONE,
    command.THE_CODE,
    command.ORDER_TEST,
    command.SUMS,
    command.CANARY,
)


def _redden(patch: pytest.MonkeyPatch, home: Path, name: str) -> None:
    """One of the pre-flight's six reds, planted at its own source."""
    if name == command.QUALITY:
        (home / "quality.record").write_text("RED: VUSA's close is wrong\n", encoding="utf-8")
    elif name == command.PHONE:
        refused = Mock(side_effect=messenger.Undelivered("refused, 403"))
        patch.setattr(messenger, "telegram", lambda _env: refused)
    elif name == command.THE_CODE:
        patch.setattr(command, "_git", tc._git_says(" M desk/book.py"))
    elif name == command.ORDER_TEST:
        (home / "conformance").mkdir()
        old = home / "conformance" / "trades-london-20261106-1005.csv"
        old.write_text("at,step\n", encoding="utf-8")
    else:
        probe = "whole" if name == command.SUMS else "canary"
        patch.setattr(audit, probe, Mock(side_effect=audit.Broken("RED")))


@pytest.mark.parametrize("name", NAMES)
def test_on_paper_a_red_check_is_told_by_name_and_halts_no_buying(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    name: str,
) -> None:
    """The line, both records and the message to his phone name the red; no halt is called, and
    the tickets' own reading of the line lets them buy."""
    tc._world(monkeypatch)
    _redden(monkeypatch, tmp_path, name)
    desk = tmp_path / "desk"
    assert tc._run(tmp_path, tc.MON, "--preflight", **tc.KEYS) == 1, "a red check read as ready"
    line = capsys.readouterr().out.strip()
    assert not halt.kept(desk), f"a red check halted the paper desk: {line}"
    assert line.startswith(f"PREFLIGHT Mon 16 Nov: NOT READY{command.WARNS}. {name}: "), line
    assert (desk / command.PREFLIGHTS).read_text(encoding="utf-8").strip() == line
    checks = json.loads((desk / "preflight.json").read_text(encoding="utf-8"))["checks"]
    assert [c["name"] for c in checks if not c["ready"]] == [name]
    (told,) = (n for n in running_notes.notes(desk) if n.what.startswith("trouble pre-flight "))
    assert name in told.words and "stops no buying" in told.words
    phone = Mock(return_value=1)
    home = replace(command._desk(desk, phone, tmp_path), mail=None)
    running_say._say(home, tc.MON + timedelta(hours=1), running.UNASKED)
    assert any(name in sent.args[0] for sent in phone.call_args_list), phone.call_args_list
    assert ticket_answers._unready(desk, tc.MON.date()) is None


@pytest.mark.parametrize("name", NAMES)
def test_at_any_door_but_the_paper_one_the_same_red_halts_buying(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    name: str,
) -> None:
    tc._world(monkeypatch)
    tc._elsewhere(monkeypatch)
    _redden(monkeypatch, tmp_path, name)
    assert tc._run(tmp_path, tc.MON, "--preflight", **tc.KEYS) == 1
    assert f"NO-GO. {name}: " in capsys.readouterr().out
    assert [h.by for h in halt.in_force(tmp_path / "desk")] == [command.PREFLIGHT]


def test_a_gateway_that_answers_for_a_live_account_is_no_paper_desk_and_a_red_halts(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The desk's one door refuses a live account by name; seen so, nothing is only a warning."""
    tc._world(monkeypatch)
    live = paper.NotPaper("account 'U7654321' is not a paper account: this desk is paper only")
    monkeypatch.setattr(paper, "dial", Mock(side_effect=live))
    _redden(monkeypatch, tmp_path, command.QUALITY)
    assert tc._run(tmp_path, tc.MON, "--preflight", **tc.KEYS) == 1
    line = capsys.readouterr().out
    assert "NO-GO. the quality record: " in line and "NotPaper: account 'U7654321'" in line, line
    assert [h.by for h in halt.in_force(tmp_path / "desk")] == [command.PREFLIGHT]


def test_on_paper_the_pre_flights_old_halt_is_lifted_though_a_check_is_red_and_his_never(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The halt of 25 Dec still stood on the 27th. The next pre-flight on paper lifts its own,
    red or not; the operator's and the crash watch's stand, and the line says no buy goes."""
    tc._world(monkeypatch)
    desk = tmp_path / "desk"
    before = tc.MON - timedelta(days=2)
    halt.call(desk, before, "a red night", command.PREFLIGHT, his=False)
    his = halt.call(desk, before, "his word")
    crash = halt.call(desk, before, "the market fell 5%", "watch", his=False)
    _redden(monkeypatch, tmp_path, command.QUALITY)
    assert tc._run(tmp_path, tc.MON, "--preflight", **tc.KEYS) == 1
    line = capsys.readouterr().out
    assert halt.in_force(desk) == (his, crash), line
    assert halt.kept(desk)[0].lifted == (tc.MON, command.WARNED, command.PREFLIGHT)
    assert f"NOT READY{command.WARNS}, BUT NO BUY GOES: a halt is in force. " in line, line


def test_a_damaged_record_of_notes_is_one_more_named_red_and_the_line_is_still_kept(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Blind read of 27 Dec: with running.csv damaged a red raised, so no line, record or name."""
    tc._world(monkeypatch)
    desk = tmp_path / "desk"
    desk.mkdir()
    (desk / running_notes.NOTES).write_text("not,the,notes,record\n", encoding="utf-8")
    monkeypatch.setattr(command, "_code", lambda *_: "checked")
    _redden(monkeypatch, tmp_path, command.QUALITY)
    halt.call(desk, tc.MON, "a red night", command.PREFLIGHT, his=False)
    assert tc._run(tmp_path, tc.MON, "--preflight", **tc.KEYS) == 1
    line = capsys.readouterr().out.strip()
    wrong = line.partition(" Ready: ")[0]
    assert "the quality record: ValueError: RED" in wrong, line
    assert f"{command.NOTES_KEPT}: ValueError: " in wrong and running_notes.NOTES in wrong, line
    assert (desk / command.PREFLIGHTS).read_text(encoding="utf-8").strip() == line
    assert not halt.in_force(desk), "a damaged record of notes kept the desk halted"
    assert (desk / doubt.DOUBTED.format(tc.MON.date())).exists(), "the doubt was lost"


def test_a_second_cause_of_the_same_check_is_told_too_and_the_same_cause_once(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Blind read of 27 Dec: "SMGB pence for pounds", half an hour after VUSA's, was never told."""
    tc._world(monkeypatch)
    record = tmp_path / "quality.record"
    for minutes, cause in ((0, "VUSA's close is wrong"), (30, "SMGB pence for pounds")) * 2:
        record.write_text(f"RED: {cause}\n", encoding="utf-8")
        tc._run(tmp_path, tc.MON + timedelta(minutes=minutes), "--preflight", **tc.KEYS)
    notes = [n.words for n in running_notes.notes(tmp_path / "desk") if "WARNING" in n.words]
    assert len(notes) == 2 and "VUSA" in notes[0] and "SMGB" in notes[1], notes


def test_the_same_cause_an_hour_older_is_one_cause(tmp_path: Path) -> None:
    said = "the quality record: ValueError: {} hours old with no verdict at 2026-11-16T{}Z"
    for n in (144, 145):
        assert not command._tell(tmp_path, tc.MON, [said.format(n, f"0{n - 137}:15")], green=False)
    assert len(running_notes.notes(tmp_path)) == 1


@pytest.fixture
def warned(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Callable[..., book.Sent]:
    """The send path of a paper desk whose pre-flight has just warned: a buy of 10 at 50 pounds."""
    tc._world(monkeypatch)
    _redden(monkeypatch, tmp_path, command.QUALITY)
    tc._run(tmp_path, tc.MON, "--preflight", **tc.KEYS)
    monkeypatch.setattr(doubt, "_today", tc.MON.date)
    broker = Pretend(WEEK, {})
    broker.open(OPEN)

    def send(name: str, standing: Standing | None = None, **changed: object) -> book.Sent:
        order = Order(name, SIX[0], 10, *map(Decimal, (50, 1, 45)), market=Decimal(50))
        order = replace(order, **changed)  # type: ignore[arg-type]
        given = {} if standing is None else {"standing": standing}
        return book.send(tmp_path / "desk", broker, order, ROOM, **given)  # type: ignore[arg-type]

    send.broker = broker  # type: ignore[attr-defined]
    return send


def test_after_a_warning_a_buy_goes_and_one_order_whose_own_price_is_bad_is_refused_at_the_gate(
    warned: Callable[..., book.Sent],
) -> None:
    """A price a hundred times the broker's latest (pence for pounds), and shares past a fifth of
    the capital, and any buy past the day's loss limit, are each refused by name; the sound order
    of the same line goes."""
    with pytest.raises(Refused, match="A sized on 5000"):
        warned("o-pence", quantity=1, price=Decimal(5000), stop=Decimal(45), market=Decimal(50))
    with pytest.raises(Refused, match="a fifth"):
        warned("o-large", quantity=41)
    with pytest.raises(Refused, match="loss"):
        warned("o-loss", standing=Standing(Decimal(5000), Decimal(5000), 0))
    assert warned("o-good", market=Decimal(50)).filled == 10


def test_after_a_warning_his_halt_and_the_kill_switch_still_stop_every_buy(
    warned: Callable[..., book.Sent], tmp_path: Path
) -> None:
    desk = tmp_path / "desk"
    halt.call(desk, tc.MON, "his word")
    with pytest.raises(Stopped) as refusal:
        warned("o-1")
    assert refusal.value.blocker is Blocker.HALT
    book.turn(desk, book.Switch.ON, tc.MON, "his word")
    with pytest.raises(Stopped) as refusal:
        warned("o-2")
    assert refusal.value.blocker is Blocker.KILL


def test_a_red_price_check_refuses_the_line_it_names_and_a_buy_far_under_its_live_price_alone(
    warned: Callable[..., book.Sent], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The line found wrong is refused that day, its sale goes, one the broker was only silent on
    is not named; 1,000 shares at 0.50 beside a live 50 are refused. A green check or a new day
    ends it, and a check that says neither does not."""
    assert warned("o-held").filled == 10
    quiet = (
        "B 2026-11-13: the broker gave no bar to check against: "
        "Refused(reason='B: no 1d bars heard in 45 s of asking', holds_none=False)"
    )
    record, wrong = tmp_path / "quality.record", "A 2026-11-13: held close 5, broker's 50"

    def check(said: str) -> None:
        record.write_text(f"{said}\n", encoding="utf-8")
        tc._run(tmp_path, tc.MON, "--preflight", **tc.KEYS)

    check(f"RED: {quiet}; {wrong}")
    check("green, no date")
    with pytest.raises(Stopped, match=f"not bought today: .*{wrong}") as named:
        warned("o-named")
    assert named.value.blocker is Blocker.GATE
    pence = {"quantity": 1000, "price": Decimal("0.5"), "stop": Decimal("0.45")}
    with pytest.raises(Stopped, match="more than a tenth under"):
        warned("o-low", line=SIX[1], **pence)
    assert warned("o-other", line=SIX[1], market=None).filled == 10
    broker = warned.broker  # type: ignore[attr-defined]
    assert book.send(tmp_path / "desk", broker, Sale("s-1", SIX[0], 10), ROOM).filled == 10
    monkeypatch.setattr(doubt, "_today", lambda: tc.MON.date() + timedelta(days=1))
    assert warned("o-new-day").filled == 10
    monkeypatch.setattr(doubt, "_today", tc.MON.date)
    check(f"ok at {tc.MON:%Y-%m-%dT%H:%M}Z")
    assert warned("o-green").filled == 10


def _doubted(patch: pytest.MonkeyPatch, root: Path, found: str) -> None:
    """The desk of 11 Nov 2025 whose price check that morning was red, finding this."""
    patch.setattr(doubt, "_today", lambda: TUE)
    root.mkdir(parents=True, exist_ok=True)
    doubt.keep(root, TUE, f"{command.QUALITY}: ValueError: RED: {found}")


def test_a_line_the_broker_only_refused_is_not_named_and_one_whose_held_price_is_wrong_is(
    warned: Callable[..., book.Sent], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Third blind read: the broker's own 162, said of all 22 lines, refused each for the day. Only
    the price check's two findings on a price name a line, in the words its own code writes."""
    refused = Refusal(
        "the broker's 162: Historical Market Data Service error message:Trading TWS session is "
        "connected from a different IP address; A: held elsewhere"
    )
    on, desk = date(2026, 11, 13), tmp_path / "desk"
    hot, bar = tmp_path / "hot.db", replace(BAR, day=on)
    monkeypatch.setattr(quality_due, "last_session", lambda *_: on)

    def check(answers: dict[Line, Sequence[Bar] | Refusal]) -> None:
        red = quality.check_records(hot, answers, lambda line, _: answers[line], tc.MON)
        assert len(red) == 22, red
        doubt.keep(desk, tc.MON.date(), "")
        doubt.keep(desk, tc.MON.date(), f"{command.QUALITY}: ValueError: RED: {'; '.join(red)}")

    lines = [*SIX, *(Line(f"L{n}", "LSE", "GBP", 1) for n in range(16))]
    with bars.writing(hot) as store:
        store.daily(SIX[1], [replace(bar, close=bar.close * 2, high=bar.high * 2)])
        store.daily(SIX[2], [replace(bar, day=on - timedelta(days=1))])
    check(dict.fromkeys(lines, refused))
    assert not [x.symbol for x in lines if doubt._named(desk / DOUBT, x.symbol)]
    assert warned("o-a").filled == 10
    check(dict.fromkeys(lines, refused) | {SIX[1]: [bar], SIX[2]: [bar]})
    assert [x.symbol for x in lines if doubt._named(desk / DOUBT, x.symbol)] == ["B", "C"]
    for line, words in ((SIX[1], "B 2026-11-13: held close"), (SIX[2], "C: no daily bar held")):
        with pytest.raises(Stopped, match=f"not bought today: {words}"):
            warned(f"o-{line.symbol}", line=line)
    assert warned("o-d", line=SIX[3]).filled == 10


def test_over_twelve_steps_a_named_line_is_refused_once_and_told_once(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    desk, broker, now = _a_desk(tmp_path, monkeypatch)
    _doubted(monkeypatch, desk.root, "A 2025-11-10: held close 5, broker's 50")
    phone, made = Mock(return_value=1), 0
    for n in range(12):
        at = now + n * timedelta(minutes=5)
        if not n or rounds._again(desk.root, at, SimpleNamespace()):  # type: ignore[arg-type]
            rounds._round(desk, broker, "LSE", at)  # type: ignore[arg-type]
            made += 1
        running_say._say(replace(desk, post=phone), at, running.UNASKED)
    said = [c.args[0] for c in phone.call_args_list if c.args[0].count("A is not bought today")]
    alone = [words for words in said if "today's orders" not in words]
    assert made == 1 and not broker.submitted(), f"{made} rounds made"
    assert len(alone) == 1 and "held close 5, broker's 50" in alone[0], said


@pytest.mark.parametrize("damage", [b"\xff\xfe A", b"no record of this desk's\n", None])
def test_a_damaged_record_of_doubt_holds_back_no_buy_is_told_once_and_the_stops_still_move(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, damage: bytes | None
) -> None:
    """None: a folder in its place, which cannot be opened (PermissionError on this PC)."""
    desk, broker, now = _a_desk(tmp_path, monkeypatch)
    monkeypatch.setattr(doubt, "_today", lambda: TUE)
    moved = Mock(return_value={})
    monkeypatch.setattr(restop, "move", moved)
    path = desk.root / doubt.DOUBTED.format(TUE)
    path.mkdir() if damage is None else path.write_bytes(damage)
    for n in range(2):
        rounds._round(desk, broker, "LSE", now + n * timedelta(minutes=5))  # type: ignore[arg-type]
    assert len(broker.submitted()) == 1 and moved.called
    told = [n for n in running_notes.notes(desk.root) if "holds back no buy" in n.words]
    assert len(told) == 1, told


def test_the_zoos_and_an_incubating_rules_buys_go_on_a_red_that_names_another_line(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Second blind read: neither is given a live price, so each was held back all day."""
    bars = {YARDSTICK: tuple(replace(BAR, day=on) for on in (OPEN, TUE))}
    monkeypatch.setattr(strategy, "STRATEGIES", {})
    monkeypatch.setattr(intraday, "ZOO_DAILY", {"zoo_in": _In})
    monkeypatch.setattr(intraday, "zoo_lines", lambda: (YARDSTICK,))
    rule = (incubation.Incubated("r", _In, frozenset({YARDSTICK.symbol})),)
    for name, on in (("zoo", {"zoo": True}), ("inc", {"incubating": rule})):
        _doubted(monkeypatch, tmp_path / name, "A 2025-11-10: held close 5, broker's 50")
        broker = Pretend(bars, {})
        broker.open(TUE)
        given = {YARDSTICK: bars[YARDSTICK][:1]}, broker, ROOM, TUE, {"GBP": Decimal(1)}
        (sent,) = day.trade(tmp_path / name, *given, **on)
        assert name in sent.order_id and sent.filled, sent
