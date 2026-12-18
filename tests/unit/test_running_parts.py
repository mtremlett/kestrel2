"""What running is built of: a restart gives back only a stop that belongs to a buy; and one
line at fault at the day's check or the recovery is parked alone (pattern 20)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from functools import partial
from pathlib import Path
from typing import Any
from unittest.mock import Mock

import pytest
import test_placing as tp
from test_paper import AAPL_STOP, _account, _but, _gateway, _order
from test_reports import CENT, END, LISTED
from test_running import ACCOUNT, FILLS, MON, _desk

from desk import (
    bar_rounds,
    book,
    clearance,
    kill,
    listing,
    paper,
    placing,
    reports,
    rounds,
    running,
    running_notes,
    running_parts,
)
from desk.book_parts import keep
from desk.broker import Disconnected, Fill
from desk.lines import Line
from desk.listing import Listing, Unlisted
from desk.orders import Order, Refused
from desk.paper import Account, Holding, Resting


def test_a_line_with_no_buy_of_the_desks_is_given_no_kept_stop_back_after_a_restart(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    kill.drill(tmp_path, MON)
    zoo = Fill("e1", "20261113-zoo_rsi2-IITU", "IITU", 26, Decimal(36), date(2026, 11, 13))
    book._record(tmp_path, [zoo])
    keep(tmp_path / book.STOPS, [book.LEVELS, ("None-stop", Decimal("324"))])
    bare = _account([tp.HELD])
    sent = _gateway(monkeypatch, bare, bare, [END], bare)
    broker = tp._paper(tmp_path)
    did = running.recover(
        tmp_path,
        broker,
        LISTED,
        MON.date(),
        paper.Door(paper.DESK),
        partial(book.collect, tmp_path, broker),
    )
    assert (did, sent[1:]) == ((), [ACCOUNT, FILLS, ACCOUNT])


XXX, YYY = (Line(s, "LSE", "GBP", 1) for s in ("XXX", "YYY"))
FRI, SOON = date(2026, 11, 13), MON + timedelta(minutes=5)
#: XXX's one fault: its stop's put-back, in the broker's own ways of failing it; or its facts
PUT_BACK: dict[str, Exception] = {
    "stop refused": placing.Unprotected("the broker ended the stop, Cancelled"),
    "gateway silent": TimeoutError("timed out"),
    "link lost": Disconnected("the gateway says 2110"),
    "old stop's cancel refused": placing.NotCancelled("the broker still lists as working"),
    "no level on its price step": ValueError("under one step"),
}
FACTS = ("left LINES", "no longer listed", "listed under a new number")


class _Account:
    """The paper account of two lines held, three shares each, behind the one door: YYY under no
    stop, XXX too unless the fault is in its facts, its stop then resting under its old number."""

    def __init__(self, patch: pytest.MonkeyPatch, root: Path, fault: str) -> None:
        self.failed = PUT_BACK.get(fault)
        self.held = [Holding("DU1", s, "STK", "GBP", Decimal(3)) for s in ("XXX", "YYY")]
        self.stops = [self._stop("XXX", "1", Decimal(3600))] if fault in FACTS else []
        x: Listing | Unlisted = self._listing(XXX, "9" if fault == FACTS[2] else "1")
        x = Unlisted(XXX, "the broker lists 0 contracts") if fault == FACTS[1] else x
        self.listings = {"XXX": x, "YYY": self._listing(YYY, "2")}
        lines: tuple[Line, ...] = (XXX, YYY)
        if fault == "left LINES":
            lines = (YYY,)
            del self.listings["XXX"]
        patch.setattr(clearance, "TRADED", lines)
        patch.setattr(running, "TRADED", lines)
        patch.setattr(listing, "kept", lambda *_: self.listings)
        patch.setattr(paper, "read", lambda _door: Account(tuple(self.held), tuple(self.stops)))
        patch.setattr(reports, "read", lambda _door: ())
        settle = placing.Paper.settle

        def settled(broker: placing.Paper, listed: Listing, *rest: Any) -> None:
            if listed.line == XXX and self.failed:
                raise self.failed
            settle(broker, listed, *rest)

        patch.setattr(placing.Paper, "settle", settled)
        patch.setattr(paper, "dial", lambda talk: talk(None, None))
        patch.setattr(placing, "_rest", lambda _w, _s, ln, due, _d: self._rested(ln, due))
        kill.drill(root, MON)
        book._record(
            root, [Fill(s, f"20261113-r-{s}", s, 3, Decimal(40), FRI) for s in ("XXX", "YYY")]
        )
        kept = [(f"20261113-r-{s}-stop", Decimal(36)) for s in ("XXX", "YYY")]
        keep(root / book.STOPS, [book.LEVELS, *kept])

    @staticmethod
    def _listing(line: Line, contract: str) -> Listing:
        return Listing(line, contract, "LSEETF", 100, CENT)

    @staticmethod
    def _stop(symbol: str, contract: str, level: Decimal) -> Resting:
        three, ref = Decimal(3), f"20261113-r-{symbol}-stop"
        made = replace(AAPL_STOP, symbol=symbol, contract=contract, client="222", ref=ref)
        return replace(made, number=contract, shares=three, left=three, level=level)

    def rests(self) -> list[str]:
        """Each stop resting there: its line, its shares and its level, in pence."""
        return [f"{o.symbol} {o.left} at {o.level:.0f}" for o in self.stops]

    def _rested(self, listed: Listing, due: placing.Stop) -> None:
        assert due.level is not None
        self.stops.append(self._stop(listed.line.symbol, listed.contract, due.level))


@pytest.mark.parametrize("fault", [*PUT_BACK, *FACTS])
def test_one_lines_fault_at_the_check_and_recovery_parks_it_alone_and_every_other_line_trades(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, fault: str
) -> None:
    """THE CHECK'S AND RECOVERY'S GATE OF PATTERN 20, the rounds' being test_rounds_restop.py's:
    XXX at fault, each way in turn, in a step of the desk unattended. Nothing is raised; YYY's
    lost stop goes back for its shares and its orders are cleared; XXX is named, told to him, and
    no order of its goes. XXX is never given a second stop beside one that may still rest."""
    account, (desk, _) = _Account(monkeypatch, tmp_path, fault), _desk(tmp_path)
    broker = placing.Paper(account.listings, tmp_path, lambda: MON, desk.door)
    monkeypatch.setattr(running, "_paper", lambda *_: broker)
    for module, name, owes in (
        (rounds, "_pending", []),
        (rounds, "_again", {}),
        (running, "_owed", []),
        (bar_rounds, "_rules", {}),
    ):
        monkeypatch.setattr(module, name, lambda *_, given=owes: given)
    running._work(desk, MON, None)
    found = clearance.checks(tmp_path)[-1].found or ()
    assert found and {clearance.line_of(f) for f in found} == {"XXX"}, "parked alone"
    assert fault not in FACTS or not any(
        " is for 0" in f or " holds 0" in f for f in found
    ), "shares that cannot be read are never said to be none"
    clearance.require(tmp_path, MON, "a buy of YYY", "YYY")
    with pytest.raises(Refused, match="XXX"):
        clearance.require(tmp_path, MON, "a buy of XXX", "XXX")
    assert account.rests().count("YYY 3 at 3600") == 1, "its lost stop is back, once"
    words = [note.words for note in running_notes.notes(tmp_path)]
    assert any("XXX" in w and "every other line trades" in w for w in words), words
    buy = Order("20261116-r-YYY", YYY, 1, Decimal(40), Decimal(1), Decimal(36), session=FRI)
    y = account.listings["YYY"]
    assert isinstance(y, Listing) and broker._before(y, buy)[0] == 3, "no order of XXX's is in it"
    assert dict(broker.sides()[0]) == {"YYY": 3}
    if fault in FACTS:
        assert account.rests().count("XXX 3 at 3600") == 1
        return
    # the line left bare is said, and tried again at the next step though no round is due
    assert any(running_parts.UNRESTED in w and str(PUT_BACK[fault]) in w for w in words), words
    account.failed, before = None, len(clearance.checks(tmp_path))
    running._work(desk, SOON, None)
    assert account.rests().count("XXX 3 at 3600") == 1
    clearance.require(tmp_path, SOON, "a buy of XXX", "XXX")
    assert len(clearance.checks(tmp_path)) == before + 2  # named, put right, checked clean
    running._work(desk, SOON + timedelta(minutes=5), None)
    assert len(clearance.checks(tmp_path)) == before + 2, "nothing left to try"


def test_a_broker_silent_on_two_lines_is_not_asked_for_a_third_and_each_is_named(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """One silent line is that line's; a second is the broker's, and each waits out the door's
    time: the rest are said not asked, so a step ends inside its own."""
    account = _Account(monkeypatch, tmp_path, "gateway silent")
    levels = book.levels(tmp_path)
    for name in ("ZZZ", "WWW"):
        account.listings[name] = account._listing(Line(name, "LSE", "GBP", 1), "3")
        account.held.append(replace(account.held[0], symbol=name))
        book._record(tmp_path, [Fill(name, f"20261113-r-{name}", name, 3, Decimal(40), FRI)])
        levels = {**levels, f"20261113-r-{name}-stop": Decimal(36)}
    keep(tmp_path / book.STOPS, [book.LEVELS, *levels.items()])
    silent = Mock(side_effect=TimeoutError("timed out"))
    monkeypatch.setattr(placing.Paper, "settle", silent)
    door = paper.Door(paper.DESK)
    broker = placing.Paper(account.listings, tmp_path, lambda: MON, door)
    did = running.recover(tmp_path, broker, account.listings, MON.date(), door, lambda: None)
    assert silent.call_count == 2 and [d.split()[0] for d in did] == ["XXX", "YYY", "ZZZ", "WWW"]
    assert all(running_parts.UNRESTED in d for d in did) and "not asked" in did[2]
    assert "ZZZ" not in did[3].split("silent on")[-1], "a line never asked is never called silent"


def test_two_lines_always_silent_never_keep_a_third_without_its_stop(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """XXX and YYY never answer: the step after, the line not reached (ZZZ) is asked first and
    gets its stop, and what was told of the two is not told again in the same words."""
    account = _Account(monkeypatch, tmp_path, "gateway silent")
    account.listings["ZZZ"] = account._listing(Line("ZZZ", "LSE", "GBP", 1), "3")
    account.held.append(replace(account.held[0], symbol="ZZZ"))
    book._record(tmp_path, [Fill("ZZZ", "20261113-r-ZZZ", "ZZZ", 3, Decimal(40), FRI)])
    levels = {**book.levels(tmp_path), "20261113-r-ZZZ-stop": Decimal(36)}
    keep(tmp_path / book.STOPS, [book.LEVELS, *levels.items()])
    asked: list[str] = []

    def settle(_b: placing.Paper, listed: Listing, *_rest: Any) -> None:
        asked.append(listed.line.symbol)
        if listed.line != Line("ZZZ", "LSE", "GBP", 1):
            raise TimeoutError("timed out")

    monkeypatch.setattr(placing.Paper, "settle", settle)
    door = paper.Door(paper.DESK)
    broker = placing.Paper(account.listings, tmp_path, lambda: MON, door)
    step = partial(running.recover, tmp_path, broker, account.listings, MON.date(), door)
    first = step(lambda: None)
    running_notes._note(tmp_path, MON, running_notes.RECOVERED, "; ".join(first))
    asked.clear()
    second = step(lambda: None)
    assert asked == ["ZZZ", "XXX", "YYY"], "the silent are asked last"
    assert second == ("ZZZ left under one stop for 3 shares",), "a refusal is told once"
    running_notes._note(tmp_path, SOON, running_notes.RECOVERED, "; ".join(second))
    check = clearance.Check(SOON, ("XXX is for 0",))
    assert running_parts.unrested(tmp_path, check), "the two still owed are tried again"


def test_an_own_order_on_a_line_neither_listed_nor_held_still_stops_the_check(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The desk cannot say whose line it is, and it could sell short: raised, so no order goes."""
    account = _Account(monkeypatch, tmp_path, "")
    account.stops.append(account._stop("ZZZ", "7", Decimal(10)))
    with pytest.raises(ValueError, match="ZZZ"):
        clearance.check(tmp_path, MON, paper.Door(paper.DESK))
    with pytest.raises(Refused, match="has not come back"):
        clearance.require(tmp_path, MON, "a buy of YYY", "YYY")


def test_a_refusal_after_a_recovery_is_told_anew_and_owed(tmp_path: Path) -> None:
    """XXX refused, then left under its stop, then refused in the same words: told again, owed."""
    refused = f"XXX {running_parts.UNRESTED}: TimeoutError('timed out')"
    for at, piece in ((MON, refused), (SOON, "XXX left under one stop for 3 shares")):
        running_notes._note(tmp_path, at, running_notes.RECOVERED, piece)
    owed = running_parts._pending(tmp_path, MON.date())
    assert owed == {}, "a line left under its stop is settled"
    running_notes._note(tmp_path, SOON + timedelta(minutes=5), running_notes.RECOVERED, refused)
    assert running_parts._pending(tmp_path, MON.date()) == {"XXX": (True, refused)}


def test_a_spent_conversation_is_silence_both_when_said_and_when_read_back(tmp_path: Path) -> None:
    """A line ended by the door's time limit is owed as silent, like a bare timeout."""
    said = f"XXX {running_parts.UNRESTED}: {paper.Spent('over the limit')!r}"
    running_notes._note(tmp_path, MON, running_notes.RECOVERED, said)
    assert running_parts._pending(tmp_path, MON.date())["XXX"][0]


def test_a_desk_stop_one_share_short_is_put_right_beside_the_zoos_shares_and_under_an_older_buy(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    older, newer, zoo = "20261113-rsi2-IITU", "20261116-rsi2-IITU", "20261113-zoo_rsi2-IITU"
    fill = partial(Fill, symbol="IITU", price=Decimal(36), day=MON.date())
    zoo_fill, zoo_stop = (
        fill("z", zoo, quantity=1),
        _order("9", "SELL STP", f"{zoo}-stop", "PreSubmitted", 1, "224"),
    )
    both = [fill("e1", older, quantity=24), zoo_fill]
    two = [fill("e1", older, quantity=20), fill("e2", newer, quantity=4)]

    def short(ref: str, left: int) -> tuple[Sequence[str], Sequence[str]]:
        return _order("7", "SELL STP", f"{ref}-stop", "PreSubmitted", left)

    cases: list[
        tuple[str, int, list[Fill], tuple[Sequence[str], ...], list[Sequence[Sequence[str]]]]
    ]
    cases = [
        ("beside", 25, both, (*short(older, 23), *zoo_stop), [tp.RESTS, [tp.ENDED_7]]),
        ("older", 24, two, short(older, 23), [tp.RESTS, [tp.ENDED_7]]),
        ("matching", 25, both, (*short(older, 24), *zoo_stop), []),
        ("zoo's own", 1, [zoo_fill], zoo_stop, []),
    ]
    for name, held, fills, stops, rests in cases:
        root = tmp_path / name
        kill.drill(root, MON)
        book._record(root, fills)
        account = _account([_but(tp.HELD, 14, str(held))], *stops)
        sent = _gateway(monkeypatch, account, account, [END], account, *rests)
        broker = tp._paper(root)
        door = paper.Door(paper.DESK)
        did = running.recover(
            root, broker, LISTED, MON.date(), door, partial(book.collect, root, broker)
        )
        if rests:
            want = tp._msg(tp.AT_STOP | {17: "24", 20: "171.5", 26: f"{older}-stop"})
            assert did == ("IITU left under one stop for 24 shares",) and want in sent
        else:
            assert did == () and sent[1:] == [ACCOUNT, FILLS, ACCOUNT]
