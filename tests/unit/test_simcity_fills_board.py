"""The fills replay asks whether the board stood behind each judged strategy's buy."""

from __future__ import annotations

import csv
import json
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from desk import book, command, keeper, orders, simcity_fills, tickets, venues
from desk.broker import Fill
from desk.lines import YARDSTICK
from desk.store import Bar
from lab import judge_counted, judge_top

EVE, DAY = date(2027, 1, 5), date(2027, 1, 6)  #: the close decided on, and the day of the fill
NAME, PRICE = "trend-blend", Decimal(100)
ORDER = f"{EVE:%Y%m%d}-{tickets.FRONT}{tickets.said(NAME)}-{YARDSTICK.symbol}"
Answers = list[tuple[date, str]]  #: each answer the board kept: the day judged, the verdict


def _answer(verdict: str, on: date, *failed: str) -> dict[str, Any]:
    """A whole answer of the board, each rung of the ladder asked and those named refusing."""
    rungs = {name: [name not in failed, 0.0, 0.0] for name in judge_counted.landed()}
    return {"strategy": NAME, "verdict": verdict, "rungs": rungs, "judged": str(on)}


def _ranked(data: Path, answer: dict[str, Any], close: date, ran: date, place: str) -> None:
    """One run of the best five kept as its own command keeps it: the name is put in for `place`,
    unless the ranking's own rule bars its answer, which is then kept as why it is out."""
    why = judge_top.why_out(answer)
    here = {w: [NAME] if w == place and not why else [] for w in judge_top.WEATHERS}
    row = {"at": f"{ran}T22:00:00+00:00", "day": str(close), "weather": judge_top.WEATHERS[0]}
    path = data / judge_top.TOP_KEPT
    path.parent.mkdir(exist_ok=True)
    with path.open("a", encoding="utf-8") as kept:
        out = {NAME: why} if why else {}
        kept.write(json.dumps(row | {"in": here, "figures": {}, "out": out}) + "\n")


def test_a_judged_strategys_buy_the_board_never_stood_behind_is_named(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Its line, share and stop are right every time: only the board's part differs."""
    days = venues.sessions("LSE", EVE - timedelta(60), EVE)
    bars = [Bar(on, PRICE, PRICE, PRICE, PRICE, 10**7) for on in days]
    monkeypatch.setattr(keeper, "saved", lambda *_: ({YARDSTICK: bars}, frozenset()))
    monkeypatch.setattr(command, "rates", lambda *_: {"GBP": Decimal(1)})
    level = {f"{ORDER}-stop": orders.stop_under(YARDSTICK, PRICE)}
    monkeypatch.setattr(book, "levels", lambda _root: level)

    def replayed(name: str, tier: str | None, answers: Answers) -> tuple[int, str]:
        """The command's code and last line; no tier: the desk kept no ticket for the order."""
        root = tmp_path / name / command.ROOT
        root.mkdir(parents=True)
        book.record_rates(root, DAY, {"GBP": Decimal(1)})
        fill = f"t1,{ORDER},{YARDSTICK.symbol},1,{PRICE},{DAY}"
        head = "execution_id,order_id,symbol,quantity,price,day"
        (root / "ledger.csv").write_text(f"{head}\n{fill}\n", "utf-8")
        with (root / tickets.SENT_ON).open("w", newline="", encoding="utf-8") as sent:
            kept = csv.writer(sent)
            kept.writerow(tickets.SENT_HEADER)
            if tier is not None:
                kept.writerow([ORDER, tickets.said(NAME), tier, tickets.DOLLARS, "0.00"])
        board = root.parent / tickets.BOARD_KEPT
        board.parent.mkdir()
        rows = [{"strategy": NAME, "verdict": v, "judged": str(on)} for on, v in answers]
        board.write_text("".join(json.dumps(r) + "\n" for r in rows), "utf-8")
        code = simcity_fills.main({"KESTREL2_DATA": str(tmp_path / name)})
        return code, capsys.readouterr().out.splitlines()[-1]

    trial, no = "paper trial", "refused"
    before, after = EVE - timedelta(1), DAY + timedelta(1)
    right: dict[str, tuple[str, Answers]] = {
        "on trial": (trial, [(before, no), (EVE, trial)]),
        "refused only after": (trial, [(EVE, trial), (after, no)]),
        "refused later that day": (trial, [(EVE, trial), (DAY, no)]),
        "allowed that morning": (trial, [(EVE, no), (DAY, trial)]),
        "passed, its last year unseen": (trial, [(EVE, "passed")]),
        "passed": ("passed", [(EVE, "passed")]),
    }
    for name, (tier, answers) in right.items():
        code, last = replayed(name, tier, answers)
        assert (code, last) == (0, "1 of 1 buys judged, none differs"), f"{name}: {last}"

    wrong: dict[str, tuple[str | None, Answers]] = {
        "no ticket kept": (None, [(EVE, trial)]),
        "refused before the buy": (trial, [(before, trial), (EVE, no)]),
        "allowed only after": (trial, [(before, no), (after, trial)]),
        "never judged": ("top five", []),
        "a trial called a pass": ("passed", [(EVE, trial)]),
    }
    for name, (ticket, answers) in wrong.items():
        code, last = replayed(name, ticket, answers)
        assert code == 1, f"{name}: a buy the board never stood behind was passed: {last}"
        assert last.startswith("fill t1: rule recorded "), f"{name}: {last}"


def test_a_resent_ticket_is_the_order_it_resends_and_nothing_kept_backs_no_buy(
    tmp_path: Path,
) -> None:
    """The resend finds the first order's ticket; no files at all, or a tier unknown, is named."""
    fill = Fill("t1", f"{ORDER}-r1", YARDSTICK.symbol, 1, PRICE, DAY)
    stops = {f"{fill.order_id}-stop": orders.stop_under(YARDSTICK, PRICE)}
    room, rates = orders.Settings(command.CAPITAL), {"GBP": Decimal(1)}

    def told(data: Path | None) -> list[str]:
        found = simcity_fills.replay(lambda *_: (), {}, [fill], stops, room, rates, data=data)
        return [m.replayed for m in found]

    assert told(None) == [], "with no data folder it is answered as before"
    assert told(tmp_path) == ["no ticket kept for its order"]
    sent = tmp_path / command.ROOT / tickets.SENT_ON
    sent.parent.mkdir(parents=True)
    sent.write_text(f"order,tier\n{ORDER},top five\n", "utf-8")
    assert told(tmp_path) == [f"no answer of the board by {DAY}"]
    board = tmp_path / tickets.BOARD_KEPT
    board.parent.mkdir()
    row = _answer("refused", EVE, "luck")
    board.write_text(json.dumps(row) + "\n", "utf-8")
    _ranked(tmp_path, row, EVE, EVE, judge_top.WEATHERS[0])
    assert told(tmp_path) == []
    sent.write_text(f"order,tier\n{ORDER},gold\n", "utf-8")
    assert told(tmp_path) == ["no tier the desk knows"]


def test_simcity_fills_name_a_top_five_buy_whose_kept_answer_is_barred_from_a_place(
    tmp_path: Path,
) -> None:
    """A place is the ranking's to give: an answer it bars, or a name it put in no place of the
    weather at the close decided on, backs no top five buy; refused by luck alone, it may."""
    fill = Fill("t1", ORDER, YARDSTICK.symbol, 1, PRICE, DAY)
    stops = {f"{ORDER}-stop": orders.stop_under(YARDSTICK, PRICE)}
    room, rates = orders.Settings(command.CAPITAL), {"GBP": Decimal(1)}
    now, other = judge_top.WEATHERS[:2]
    before, after = EVE - timedelta(1), DAY + timedelta(1)

    def told(name: str, answer: dict[str, Any], *runs: tuple[date, date, str]) -> list[str]:
        """The replay's words on the buy; each run: the close it read, the day it ran, the place."""
        data = tmp_path / name
        sent, board = data / command.ROOT / tickets.SENT_ON, data / tickets.BOARD_KEPT
        for path in (sent, board):
            path.parent.mkdir(parents=True)
        sent.write_text(f"order,tier\n{ORDER},top five\n", "utf-8")
        board.write_text(json.dumps(answer) + "\n", "utf-8")
        for close, ran, place in runs:
            _ranked(data, answer, close, ran, place)
        found = simcity_fills.replay(lambda *_: (), {}, [fill], stops, room, rates, data=data)
        return [m.replayed for m in found]

    lucky = _answer("refused", EVE, "luck")
    assert told("placed", lucky, (EVE, EVE, now)) == []
    assert told("placed, out a day later", lucky, (EVE, EVE, now), (DAY, after, other)) == []

    barred = {"UNPROVEN": _answer("unproven", EVE)}
    barred |= {f"refused by {r}": _answer("refused", EVE, r) for r in judge_top.NEVER_WAIVED}
    said = {why: told(why, answer, (EVE, EVE, now)) for why, answer in barred.items()}
    passed = [why for why, words in said.items() if not words]
    assert passed == [], f"a top five buy was called clean on an answer {', '.join(passed)}"
    for why, words in said.items():
        assert why in words[0], f"the ranking's own reason is not told: {words}"

    unplaced: dict[str, tuple[tuple[date, date, str], ...]] = {
        "never ranked": (),
        "placed in another weather": ((EVE, EVE, other),),
        "placed on an older close": ((before, before, now),),
        "placed only after the buy": ((EVE, after, now),),
    }
    for name, runs in unplaced.items():
        assert told(name, lucky, *runs), f"{name}: a top five buy no ranking gave a place is clean"
