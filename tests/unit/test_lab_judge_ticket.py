"""The paper ticket: a promoted board strategy's buy, sized by the desk's own rule, never sent."""

import ast
import importlib
import json
from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from last_year import answered

from desk import orders
from desk.command import CAPITAL
from desk.lines import TAG, Line
from desk.store import Bar
from desk.strategy import Action, Decision
from lab import judge_board as jb
from lab import judge_counted, judge_final, judge_results, search_door
from lab import judge_ticket as jt
from lab.card_barred import TWIN
from lab.judge_book import FULL

FOUND = datetime(2026, 12, 21)
AFTER = datetime(2026, 10, 24, 2, tzinfo=UTC)  #: the night after the planted year's last session
NEVER_SENT = {"desk.broker", "desk.paper", "desk.book", "desk.live", "desk.placing"}


def test_a_promoted_board_strategy_gets_one_paper_ticket_sized_by_the_desks_own_rule_and_none_sent(
    tmp_path: Path,
) -> None:
    """Dual momentum on a planted year where US shares beat cash and developed shares beat both
    holds developed shares: its ticket is one buy of that fund, the very order the desk's own
    sizing makes, kept once in the desk's root however often it is asked, and nothing that sends.
    RB-378: that year is each fund's with its dividends in, the prices the board judges on; as
    traded, developed shares fall and would never be held, and only price the buy."""
    judge_ticket = importlib.import_module("lab.judge_ticket")
    funds = jb.funds()
    days = [d for d in (date(2025, 9, 1) + timedelta(n) for n in range(420)) if d.weekday() < 5]
    rise = {0: Decimal("0.2"), 1: Decimal("0.6")}  #: US shares, developed shares; the rest flat
    traded = {0: Decimal("0.1"), 1: Decimal("-0.3")}
    n = len(days) - 1

    def bars(i: int, rise: dict[int, Decimal]) -> list[Bar]:
        out: list[Bar] = []
        for k, d in enumerate(days):
            close = (100 * (1 + rise.get(i, Decimal(0)) * k / n)).quantize(Decimal("0.01"))
            out.append(Bar(d, close, close, close, close, 0))
        return out

    planted = {fund.symbol: bars(i, traded) for i, fund in enumerate(funds)}
    planted |= {fund.symbol + TAG: bars(i, rise) for i, fund in enumerate(funds)}
    fx = Decimal("0.8")
    judge_counted.keep(tmp_path, judge_counted.mark(), {}, (), FOUND)
    passed = judge_final.Final(judge_final.Verdict.PASSED, (), 1.0)
    for name in ("dual momentum", "trend blend", "ten-month average"):
        judge_final.record(tmp_path, name, passed, {}, FOUND)
        judge_results.keep(tmp_path, name, "passed", {}, FOUND.date(), judge_counted.mark())
        answered(tmp_path, name)
    made = judge_ticket.make(
        "dual momentum", lambda line: planted[line.symbol], tmp_path, fx, now=AFTER
    )
    again = judge_ticket.make(
        "dual momentum", lambda line: planted[line.symbol], tmp_path, fx, now=AFTER
    )
    developed, last = funds[1], planted[funds[1].symbol][-1]
    decision = Decision("dual momentum", developed.symbol, last.day, Action.BUY)
    expected = orders.size(decision, developed, last.close, fx, orders.Settings(CAPITAL), {})
    assert made == again == (expected,)
    assert expected.quantity > 0
    kept = (tmp_path / judge_ticket.TICKETS).read_text(encoding="utf-8").splitlines()
    assert [(json.loads(k)["order"], json.loads(k)["shares"]) for k in kept] == [
        (expected.order_id, expected.quantity)
    ]
    blend = judge_ticket.make("trend blend", lambda ln: planted[ln.symbol], tmp_path, fx, now=AFTER)
    ninth = orders.Settings(CAPITAL * (FULL // 9) / FULL / 4, holdings=1)  #: a ninth, a quarter in
    assert blend == tuple(
        orders.size(
            Decision("trend blend", f.symbol, last.day, Action.BUY),
            *(f, planted[f.symbol][-1].close, fx, ninth, {}),
        )
        for f in funds[:2]
    )
    named = judge_ticket.make(
        "ten-month average", lambda ln: planted[ln.symbol], tmp_path, fx, now=AFTER
    )
    assert [orders.strategy_of(o.order_id) for o in named] == ["ten month average"] * len(named)
    assert [o.line for o in named] == list(funds[:2])  #: RB-379: its hyphens never split an id
    source = Path(str(judge_ticket.__file__)).read_text(encoding="utf-8")
    imported: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            imported |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported |= {node.module} | {f"{node.module}.{a.name}" for a in node.names}
    assert not imported & NEVER_SENT, imported & NEVER_SENT


def test_a_rule_of_the_frozen_list_the_board_passed_gets_its_paper_ticket_from_its_own_decision(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Permanent trend, frozen under its present code and passed by the board, on a planted year
    where US shares alone rise over their ten-month average: its ticket is one buy of US shares,
    under its own name, kept once in the desk's root; made from the rule's own decision on the
    sessions' days, as the board made it, never refused as a rule the catalogue lacks."""
    judge_ticket = importlib.import_module("lab.judge_ticket")
    name = "permanent trend"
    frozen = tmp_path / "search_registered.toml"
    frozen.write_text(f'[code]\n"{name}" = "{search_door.code_mark(name)}"\n', encoding="utf-8")
    monkeypatch.setattr(search_door, "FROZEN_CODE", frozen)
    funds = jb.funds()
    days = [d for d in (date(2025, 9, 1) + timedelta(n) for n in range(420)) if d.weekday() < 5]
    n = len(days) - 1

    def bars(rise: Decimal) -> list[Bar]:
        out: list[Bar] = []
        for k, d in enumerate(days):
            close = (100 * (1 + rise * k / n)).quantize(Decimal("0.01"))
            out.append(Bar(d, close, close, close, close, 0))
        return out

    planted: dict[str, list[Bar]] = {}
    for i, fund in enumerate(funds):
        made_up = bars(Decimal("0.3" if i == 0 else "0"))
        planted[fund.symbol] = planted[fund.symbol + TAG] = made_up
    judge_counted.keep(tmp_path, judge_counted.mark(), {}, (), FOUND)
    passed = judge_final.Final(judge_final.Verdict.PASSED, (), 1.0)
    judge_final.record(tmp_path, name, passed, {}, FOUND)
    judge_results.keep(tmp_path, name, "passed", {}, FOUND.date(), judge_counted.mark())
    answered(tmp_path, name)
    made = judge_ticket.make(
        name, lambda ln: planted[ln.symbol], tmp_path, Decimal("0.8"), now=AFTER
    )
    assert [order.line for order in made] == [funds[0]]
    assert [orders.strategy_of(order.order_id) for order in made] == [name]
    assert made[0].quantity > 0
    kept = (tmp_path / judge_ticket.TICKETS).read_text(encoding="utf-8").splitlines()
    assert [json.loads(k)["order"] for k in kept] == [made[0].order_id]
    frozen.write_text(f'[code]\n"{name}" = "changed since"\n', encoding="utf-8")
    with pytest.raises(ValueError, match=f"{name} is refused: its code"):
        judge_ticket.make(name, lambda ln: planted[ln.symbol], tmp_path, Decimal("0.8"), now=AFTER)


def test_a_card_row_waits_for_a_jump_nobody_checked_in_a_fund_it_holds_or_reads(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """RB-1090: the check answered nothing for every card, so a card would buy on a split.
    The bond race card holds SPY and TLT and only reads IEF; the jumped fund alone may be sold."""
    jumped_fund = ["IEF"]

    def jumped(door: jt.Door, fund: Line) -> tuple[str, jt.Door]:
        return (f"{fund.symbol} jumped" if fund.symbol in jumped_fund else ""), door

    def door(_: Line) -> Sequence[Bar]:
        return ()

    monkeypatch.setattr(jt, "_jumped", jumped)
    spy, tlt = TWIN["SPY"], TWIN["TLT"]
    assert jt.doubt("X37", door) == jt.Wait("IEF jumped", tuple(sorted((spy, tlt))))
    jumped_fund[:] = ["TLT"]
    assert jt.doubt("X37", door) == jt.Wait("TLT jumped", (spy,))
    jumped_fund[:] = ["GLD"]
    assert jt.doubt("X37", door) == jt.Wait("", ()), "a fund it neither holds nor reads stopped it"
    monkeypatch.undo()

    def locked(_: Line) -> Sequence[Bar]:
        raise ValueError("the store is locked")

    with pytest.raises(jt.Late, match="cannot be read now"):  #: never "no jump", never a sale
        jt.doubt("X37", locked)
