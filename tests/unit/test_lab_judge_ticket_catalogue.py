"""RB-376: a catalogue rule the board passes is promoted and gets its paper ticket in a process
that never judged it; one refused, not proven or unknown gets none."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
from collections.abc import Iterator, Sequence
from dataclasses import replace
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

import numpy as np
import pytest
from last_year import answered

from desk import bars, book, day, incubation, orders, strategy, tickets, venues
from desk.broker import Pretend
from desk.command import CAPITAL, PREFLIGHTS, ROOT
from desk.grimes import GRIMES
from desk.lines import LINES, TAG, Line
from desk.store import Bar
from desk.strategy import Action, Decision
from lab import (
    history_bars,
    judge_catalogue,
    judge_counted,
    judge_facts,
    judge_fresh,
    judge_handoff,
    judge_path,
    judge_rates,
    judge_rung_walk,
    judge_ticket,
    judge_trial,
    kill_board,
    promotion,
)
from lab import judge_board as jb
from lab.judge_book import FULL
from lab.judge_final import VERDICTS, judged_size
from lab.judge_holdings import Holdings
from lab.judge_kept import Store
from lab.judge_results import RESULTS
from lab.judge_strategies import Again

EDGE, LOSER = "ema_cross", "cci_mean_revert"  #: neither an author's rule nor the board's own
SPELL, UP, DOWN = 250, 0.0013, -0.0010  #: each risky fund trends up, then down, a year each
TOO_GOOD, STEEP = "donchian_breakout", (0.0020, -0.0016)  #: too good to be true on steeper trends
FX = Decimal("0.8")
#: promotion, then the ticket, as another process does them: nothing of the board's is in it
FRESH = """
import sys
from decimal import Decimal
from pathlib import Path
from lab import judge_fresh, judge_path, judge_ticket, promotion
home, name, plan = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
(one,) = promotion.graduates(plan, home)
after = judge_path.PLANTED_NIGHT
door = judge_fresh.reader(home, after)
made = judge_ticket.make(one.strategy, door, home, Decimal("0.8"), now=after)
print("MADE", len(made))
"""


def _plan(name: str) -> str:
    return f"{{graduate: {name}; declared: {jb.FILED}; {judge_path.KILL}}}"


@pytest.fixture(scope="module")
def planted(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The market every test here but one is asked on."""
    return _market(tmp_path_factory.mktemp("planted"), UP, DOWN)


def _market(home: Path, up: float, down: float) -> Path:
    """The ten funds' dividend-in twins, a true trend in each risky one, its turns spread over the
    funds; each fund as traded is half its twin's price."""
    rng = np.random.default_rng(1)
    span = (judge_path.FIRST + timedelta(n) for n in range(judge_path.PLANTED_DAYS))
    days = [d for d in span if d.weekday() < 5]
    with bars.writing(home / bars.LIVE) as opened:
        for i, fund in enumerate(jb.funds()):
            cash = i == len(jb.funds()) - 1
            at = (np.arange(len(days)) + i * SPELL / 4.5) // SPELL % 2
            drift = 0.0001 if cash else np.where(at == 0, up, down)
            steps = rng.normal(drift, 0.001 if cash else 0.01, len(days))
            closes = [Decimal(f"{c:.2f}") for c in 100 * np.exp(np.cumsum(steps))]
            for line, share in ((replace(fund, symbol=fund.symbol + TAG), 1), (fund, 2)):
                opened.days(
                    line, [Bar(d, *(c / share,) * 4, 0) for d, c in zip(days, closes, strict=True)]
                )
    return home


WALKED: list[Store] = []  #: the walk's figures of this run of the tests, its workers' one folder
_WALK = judge_rung_walk._read


@pytest.fixture(scope="module", autouse=True)
def _walks(tmp_path_factory: pytest.TempPathFactory) -> Iterator[None]:
    """A new folder each run of the tests, so no figure outlives the code that gave it."""
    base = tmp_path_factory.getbasetemp()
    WALKED[:] = [Store((base.parent if "PYTEST_XDIST_WORKER" in os.environ else base) / "walked")]
    yield
    WALKED.clear()


def _walked_once(
    h: Holdings, mark: float, years: int, again: Again | None
) -> tuple[float | None, float]:
    """The walk rung's figure, two thirds of a judgement (55 settings and 40 cuts, each decided
    anew), asked once of a rule on one market: these tests judge one rule there five times. The four
    prices of a bar here are its close, so the closes and the days are the whole market."""
    parts = {
        "asked": repr((h.name, mark, years, again is None, h.days)),
        "closes": hashlib.sha256(h.closes.tobytes()).hexdigest(),
        "decided": hashlib.sha256(h.held().tobytes()).hexdigest(),
    }
    data = WALKED[0].keep(parts, lambda: json.dumps(_WALK(h, mark, years, again)).encode()).data
    figure, at = json.loads(data)
    return figure, at


@pytest.fixture(autouse=True)
def _given(monkeypatch: pytest.MonkeyPatch, planted: Path) -> None:
    """The board's rungs handed over proved, each still asked for real; nothing kept before."""
    monkeypatch.setattr(jb, "_up", lambda: jb.BOARD_RUNGS)
    monkeypatch.setattr(judge_rung_walk, "_read", _walked_once)
    for kept in (VERDICTS, RESULTS, judge_counted.KEPT_COUNTS, judge_ticket.TICKETS):
        (planted / kept).unlink(missing_ok=True)
    shutil.rmtree(planted / judge_trial.OPENED, ignore_errors=True)


@pytest.fixture(autouse=True)
def _facts(monkeypatch: pytest.MonkeyPatch) -> None:
    """The rules' own facts, naming the mix, so the board may keep their answers."""
    mix = tuple(fund.symbol for fund in jb.funds()[:-1])
    whole = {"market": mix, "fill": "next_open", "figures": "none printed"}
    for name in (EDGE, LOSER, TOO_GOOD):
        monkeypatch.setitem(judge_facts.RULE_FACTS, name, whole)


def _judge(home: Path, name: str, counted: bool = True) -> str:
    """The board's own command on one rule, its answer kept, its ladder counted or not."""
    if counted:
        judge_counted.keep(
            home, judge_counted.mark(), judge_rates.MEASURED, (), datetime(2026, 12, 14)
        )
    return jb.command(history_bars.reader(home), judge_path.JUDGED, only=name, keep=home)[0]


def _fresh(home: Path, name: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603 - this Python, on the words above
        [sys.executable, "-c", FRESH, str(home), name, _plan(name)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=Path(__file__).parents[2],
        timeout=120,
        check=False,
    )


def _no_ticket(home: Path, name: str) -> None:
    """Neither promotion's door nor the ticket's own gives it one, and nothing is written."""
    with pytest.raises(ValueError, match=name):
        promotion.graduates(_plan(name), home)
    with pytest.raises(ValueError, match=f"^{name}: no paper ticket, its newest answer from"):
        judge_ticket.make(name, history_bars.reader(home), home, FX, now=judge_path.PLANTED_NIGHT)
    assert not (home / judge_ticket.TICKETS).exists()


def test_a_catalogue_rule_the_board_passes_gets_its_paper_ticket_in_a_fresh_process(
    planted: Path,
) -> None:
    """A rule with a true edge passes every rung; a process that never judged it promotes it and
    makes its ticket: a buy in each fund the judged decisions hold at the last close, a ninth of the
    capital each at a quarter of the size it was judged at, sized at the fund's price as traded,
    each kept once."""
    row = _judge(planted, EDGE)
    assert f"{jb.FINAL}{jb.PASSED}; judged" in row, row
    answered(planted, EDGE)
    door = history_bars.reader(planted)
    twins = [list(door(replace(f, symbol=f.symbol + TAG))) for f in jb.funds()]
    held = judge_catalogue.decided(EDGE, twins)[-1]
    size = Decimal(
        str(judged_size(planted / VERDICTS, EDGE))
    )  #: a quarter of what it was judged at
    room = orders.Settings(CAPITAL * (FULL // 9) / FULL * size / 4, holdings=1)
    want = {}
    for fund, weight in zip(jb.funds(), held, strict=True):
        if weight:
            last = door(fund)[-1]
            buy = Decision(EDGE, fund.symbol, last.day, Action.BUY)
            order = orders.size(buy, fund, last.close, FX, room, {})
            want[order.order_id] = order.quantity
    assert 0 < len(want) < len(jb.funds()) - 1, "the plant must hold some funds and not others"
    for _ in range(2):
        ran = _fresh(planted, EDGE)
        assert (ran.returncode, ran.stdout.split()) == (0, ["MADE", str(len(want))]), ran.stderr
    kept = (planted / judge_ticket.TICKETS).read_text(encoding="utf-8").splitlines()
    assert len(kept) == len(want)
    assert {json.loads(k)["order"]: json.loads(k)["shares"] for k in kept} == want


def test_a_rule_the_board_passes_ends_in_a_placed_paper_order_and_its_recorded_cost(
    planted: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """RB-388 end to end: the board passes the planted rule, its ticket is handed over, and the
    desk's own round next session buys one share a London fund held, two lines at most, at a
    pretend broker; the day's record carries the cost. The round made again sends nothing."""
    assert jb.PASSED in _judge(planted, EDGE).rpartition(jb.FINAL)[2]
    answered(planted, EDGE)
    root = planted / ROOT
    root.mkdir()
    night = judge_path.PLANTED_NIGHT
    door = judge_fresh.reader(planted, night)
    rates = {"GBP": Decimal(1), "USD": FX}
    book.record_rates(root, door(jb.funds()[0])[-1].day, rates)
    record = kill_board.Record(
        [10_000, 12_000, 9_000, 13_000],
        [0.001, 0.003],
        3.0,
        [0.015, 0.0, 0.005, 0.0125, 0.0, -0.01, 0.0025, -0.0075],
        [0.01, -0.02, 0.015, -0.005, 0.02, -0.01, 0.005, -0.015],
    )
    file = kill_board.death_file(EDGE, record, door(jb.funds()[0])[-1].day - timedelta(1))
    kill_board.keep(root, EDGE, kill_board.Board(file.fall, file.cost, file.turnover, file.index))
    judge_handoff.hand(planted, door, night)
    given = tickets.handed(root)
    assert [(t.strategy, t.tier) for t in given.tickets] == [(EDGE, "passed")]
    assert given.day is not None
    on = venues.sessions("LSE", given.day + timedelta(1), given.day + timedelta(9))[0]
    fifty = Decimal(50)
    saved = {x: [Bar(d, *(fifty,) * 4, 10**7) for d in (given.day, on)] for x in LINES}
    broker = Pretend(saved, {})
    broker.open(on)
    (root / PREFLIGHTS).write_text(f"PREFLIGHT {on:%a %d %b}: READY. all.\n", encoding="utf-8")
    monkeypatch.setattr(strategy, "STRATEGIES", {})  #: the desk's own rules decide nothing here
    before = {x: held[:1] for x, held in saved.items()}

    def round_() -> dict[str, int]:
        sent = day.trade(root, before, broker, orders.Settings(CAPITAL), on, rates, handed=given)
        return {s.order_id: s.filled for s in sent if s.filled}

    traded = [s for s in given.tickets[0].symbols if s in {x.symbol for x in LINES}]
    want = {f"{given.day:%Y%m%d}-inc_board {EDGE}-{s}": 1 for s in traded[: incubation.MOST_OPEN]}
    assert want and round_() == want
    assert dict(broker.holdings()) == dict(broker.stops()) == {i.split("-")[2]: 1 for i in want}
    asked = broker.submitted()
    assert len(asked) == len(set(asked)) == len(want)
    assert round_() == {}
    assert broker.submitted() == asked
    kept = day.publish(root, saved, broker, orders.Settings(CAPITAL), on)
    assert kept.costs.total > 0 and kept.profit is not None and kept.profit < 0
    assert day.records(root) == (kept,)


def test_a_catalogue_rule_the_board_refuses_gets_no_ticket(planted: Path) -> None:
    row = _judge(planted, LOSER)  #: it buys what falls, on funds that fall for a year at a time
    assert f"{jb.FINAL}refused by costs, " in row and ", walk, chance, market" in row, row
    _no_ticket(planted, LOSER)


def test_a_catalogue_rule_too_good_to_be_true_is_refused_and_gets_no_ticket(tmp_path: Path) -> None:
    row = _judge(_market(tmp_path, *STEEP), TOO_GOOD)
    assert f"{jb.FINAL}refused by luck, walk; judged" in row, row  #: both, as too good to be true
    _no_ticket(tmp_path, TOO_GOOD)


def test_a_catalogue_rule_a_ladder_not_proven_judged_gets_no_ticket_even_if_passed_before(
    planted: Path,
) -> None:
    """UNPROVEN, though no rung refused it, gives none; nor does an older pass beneath it."""
    assert jb.PASSED in _judge(planted, EDGE).rpartition(jb.FINAL)[2]
    (planted / judge_counted.KEPT_COUNTS).unlink()
    row = _judge(planted, EDGE, counted=False)
    assert f"{jb.FINAL}{jb.UNPROVEN}, none refused" in row, row
    _no_ticket(planted, EDGE)


@pytest.mark.parametrize("name", ["no_such_rule", "mansfield_rs_momentum", EDGE])
def test_a_rule_unknown_unfed_or_never_judged_gets_no_ticket(planted: Path, name: str) -> None:
    _no_ticket(planted, name)


def test_a_passed_rule_whose_two_prices_end_on_different_days_gets_no_ticket(
    planted: Path,
) -> None:
    """Decided on one day's dividend-in close and priced on another's is no ticket."""
    _judge(planted, EDGE)
    door = history_bars.reader(planted)

    def behind(line: Line) -> Sequence[Bar]:
        return door(line)[:-1] if line.symbol.endswith(TAG) else door(line)

    with pytest.raises(ValueError, match=f"{EDGE}: no paper ticket, .* another day"):
        judge_ticket.make(EDGE, behind, planted, FX, now=judge_path.PLANTED_NIGHT)


def test_every_rule_the_board_can_be_asked_may_be_named_in_the_plan_and_no_other() -> None:
    """Each catalogue rule the funds can feed, its settings in its name or not; one they cannot
    feed, and that no author's or the board's own table holds, is refused."""
    names = {*jb.rules(), *promotion.JUDGEABLE} - set(GRIMES)  #: a machinery test is never named
    assert {"asset-class ranking", "ten-month average"} <= names  #: RB-379: named with hyphens
    for name in sorted(names):
        assert list(promotion.named(_plan(name))) == [name]
    with pytest.raises(ValueError, match="no strategy of the desk's"):
        promotion.named(_plan("no_such_rule"))
    for odd in ("ten--month average", "-ten-month average", "ten-month average-"):
        with pytest.raises(ValueError, match="a graduate is named as"):
            promotion.named(_plan(odd))
