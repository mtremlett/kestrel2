"""ON PAPER THE PRE-FLIGHT WARNS AND STOPS NO BUYING (O848, his 27 Dec 2026: "nothing should halt
trading"). Each red is still named in the line, on the record and to his phone. At any door but
the paper one it halts as before; his halt, the kill switch and the risk gate stand on paper too."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import replace
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock

import pytest
import test_command as tc
from test_book import MON as OPEN
from test_book import ROOM, SIX, WEEK

from desk import (
    audit,
    book,
    command,
    doubt,
    halt,
    messenger,
    paper,
    running,
    running_notes,
    running_say,
    tickets,
)
from desk.broker import Pretend
from desk.halt import Blocker, Stopped
from desk.orders import Order, Refused, Sale
from desk.risk import Standing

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
    assert tickets._unready(desk, tc.MON.date()) is None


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
    assert (desk / doubt.DOUBTED).exists(), "the doubt was lost with the notes"


def test_a_second_cause_of_the_same_check_is_told_too_and_the_same_cause_once(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Blind read of 27 Dec: "SMGB pence for pounds", half an hour after VUSA's, was never told."""
    tc._world(monkeypatch)
    record = tmp_path / "quality.record"
    for minutes, cause in ((0, "VUSA's close is wrong"), (30, "SMGB pence for pounds")) * 2:
        record.write_text(f"RED: {cause}\n", encoding="utf-8")
        tc._run(tmp_path, tc.MON + timedelta(minutes=minutes), "--preflight", **tc.KEYS)
    told = [n.words for n in running_notes.notes(tmp_path / "desk") if "WARNING" in n.words]
    assert len(told) == 2 and "VUSA" in told[0] and "SMGB" in told[1], told


@pytest.fixture
def warned(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Callable[..., book.Sent]:
    """The send path of a paper desk whose pre-flight has just warned: a buy of 10 at 50 pounds."""
    tc._world(monkeypatch)
    _redden(monkeypatch, tmp_path, command.QUALITY)
    tc._run(tmp_path, tc.MON, "--preflight", **tc.KEYS)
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


def test_while_the_prices_are_in_doubt_a_buy_waits_for_a_live_price_and_one_far_below_it_is_refused(
    warned: Callable[..., book.Sent],
) -> None:
    """Blind read of 27 Dec: 1,000 shares at 0.50 of a 50 pound line filled. With no live price
    the order alone waits, owed once more; far under the live price it is refused, and a sound
    one goes. An intraday order is priced at the broker's own newest bar, so it needs no other."""
    pence = {"quantity": 1000, "price": Decimal("0.5"), "stop": Decimal("0.45")}
    with pytest.raises(Stopped, match="no live price") as waits:
        warned("o-blind", **pence, market=None)
    assert waits.value.blocker is Blocker.CARRIED
    with pytest.raises(Stopped, match="more than a tenth under") as refused:
        warned("o-low", **pence)
    assert refused.value.blocker is Blocker.GATE
    assert warned("o-sound").filled == 10
    assert warned("20251110-rule-A-0935B", market=None).filled == 10


def test_a_line_the_red_record_names_is_not_bought_its_sale_goes_and_a_silent_one_is_not_named(
    warned: Callable[..., book.Sent], tmp_path: Path
) -> None:
    """The line the record found wrong waits alone; one the broker was only silent on is not
    named by it; and the pre-flight that reads the record green ends the doubt."""
    assert warned("o-held").filled == 10
    quiet = (
        "B 2026-11-13: the broker gave no bar to check against: "
        "Refused(reason='B: no 1d bars heard in 45 s of asking', holds_none=False)"
    )
    record = tmp_path / "quality.record"
    record.write_text(f"RED: {quiet}; A 2026-11-13: held close 5, broker's 50\n", encoding="utf-8")
    tc._run(tmp_path, tc.MON, "--preflight", **tc.KEYS)
    with pytest.raises(Stopped, match="the price check found A wrong"):
        warned("o-named")
    assert warned("o-other", line=SIX[1]).filled == 10
    broker = warned.broker  # type: ignore[attr-defined]
    assert book.send(tmp_path / "desk", broker, Sale("s-1", SIX[0], 10), ROOM).filled == 10
    record.write_text(f"ok at {tc.MON:%Y-%m-%dT%H:%M}Z\n", encoding="utf-8")
    tc._run(tmp_path, tc.MON, "--preflight", **tc.KEYS)
    assert not (tmp_path / "desk" / doubt.DOUBTED).exists()
    assert warned("o-again", line=SIX[2], market=None).filled == 10
