"""The paper ticket: a promoted board strategy's buy, sized by the desk's own rule, never sent."""

import ast
import importlib
import json
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from desk import orders
from desk.command import CAPITAL
from desk.store import Bar
from desk.strategy import Action, Decision
from lab import judge_board as jb
from lab.judge_book import FULL

NEVER_SENT = {"desk.broker", "desk.paper", "desk.book", "desk.live", "desk.placing"}


def test_a_promoted_board_strategy_gets_one_paper_ticket_sized_by_the_desks_own_rule_and_none_sent(
    tmp_path: Path,
) -> None:
    """Dual momentum on a planted year where US shares beat cash and developed shares beat both
    holds developed shares: its ticket is one buy of that fund, the very order the desk's own
    sizing makes, kept once in the desk's root however often it is asked, and nothing that sends."""
    judge_ticket = importlib.import_module("lab.judge_ticket")
    funds = jb.funds()
    days = [d for d in (date(2025, 9, 1) + timedelta(n) for n in range(420)) if d.weekday() < 5]
    rise = {0: Decimal("0.2"), 1: Decimal("0.6")}  #: US shares, developed shares; the rest flat
    n = len(days) - 1

    def bars(i: int) -> list[Bar]:
        out: list[Bar] = []
        for k, d in enumerate(days):
            close = (100 * (1 + rise.get(i, Decimal(0)) * k / n)).quantize(Decimal("0.01"))
            out.append(Bar(d, close, close, close, close, 0))
        return out

    planted = {fund.symbol: bars(i) for i, fund in enumerate(funds)}
    fx = Decimal("0.8")
    made = judge_ticket.make("dual momentum", lambda line: planted[line.symbol], tmp_path, fx)
    again = judge_ticket.make("dual momentum", lambda line: planted[line.symbol], tmp_path, fx)
    developed, last = funds[1], planted[funds[1].symbol][-1]
    decision = Decision("dual momentum", developed.symbol, last.day, Action.BUY)
    expected = orders.size(decision, developed, last.close, fx, orders.Settings(CAPITAL), {})
    assert made == again == (expected,)
    assert expected.quantity > 0
    kept = (tmp_path / judge_ticket.TICKETS).read_text(encoding="utf-8").splitlines()
    assert [(json.loads(k)["order"], json.loads(k)["shares"]) for k in kept] == [
        (expected.order_id, expected.quantity)
    ]
    ranked = judge_ticket.make("asset-class ranking", lambda ln: planted[ln.symbol], tmp_path, fx)
    third = orders.Settings(CAPITAL * (FULL // 3) / FULL)  #: a third of the account a fund
    assert ranked == tuple(
        orders.size(
            Decision("asset-class ranking", f.symbol, last.day, Action.BUY),
            *(f, planted[f.symbol][-1].close, fx, third, {}),
        )
        for f in funds[:3]
    )
    source = Path(str(judge_ticket.__file__)).read_text(encoding="utf-8")
    imported: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            imported |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported |= {node.module} | {f"{node.module}.{a.name}" for a in node.names}
    assert not imported & NEVER_SENT, imported & NEVER_SENT
