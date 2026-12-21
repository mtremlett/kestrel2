"""The paper ticket: a promoted board strategy's buy, sized by the desk's own rule, never sent."""

import ast
import importlib
import json
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from desk import orders
from desk.command import CAPITAL
from desk.lines import TAG
from desk.store import Bar
from desk.strategy import Action, Decision
from lab import judge_board as jb
from lab import judge_counted, judge_final, judge_results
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
    passed = judge_final.Final(judge_final.Verdict.PASSED, (), None)
    for name in ("dual momentum", "trend blend", "ten-month average"):
        judge_final.record(tmp_path, name, passed, {}, FOUND)
        judge_results.keep(tmp_path, name, "passed", {}, FOUND.date(), judge_counted.mark())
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
    ninth = orders.Settings(CAPITAL * (FULL // 9) / FULL, holdings=1)  #: room: a ninth each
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
