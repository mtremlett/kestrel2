"""RB-382 and RB-407: every paper trial gets a ticket of one share a line; no other
answer short of a pass gets one, and nothing does under a halt or a NO-GO pre-flight."""

from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import halt, orders
from desk.command import PREFLIGHTS
from desk.lines import TAG, Line
from desk.store import Bar
from lab import judge_board as jb
from lab import judge_counted, judge_final, judge_results, judge_ticket, judge_trial
from lab.judge_final import Final, Said, Verdict

BLEND, FX, NOW = "trend blend", Decimal("0.8"), datetime(2026, 12, 21, 20, tzinfo=UTC)
RUNGS = ("costs", "crash", "luck", "market", "survival", "walk")
MANY = 3.87  #: luck's mark raised by every rule tried


def _door(line: Line) -> Sequence[Bar]:
    """US and developed shares rise all year, the other funds stand still."""
    days = [d for d in (date(2025, 9, 1) + timedelta(n) for n in range(420)) if d.weekday() < 5]
    rising = line.symbol.removesuffix(TAG) in [f.symbol for f in jb.funds()[:2]]
    at = [Decimal(100) + (Decimal(k) / 10 if rising else 0) for k in range(len(days))]
    return [Bar(d, c, c, c, c, 0) for d, c in zip(days, at, strict=True)]


def _count(data: Path, faults: Sequence[str] = ()) -> None:
    judge_counted.keep(data, judge_counted.mark(), {}, faults, NOW)


def _answer(  # noqa: PLR0913 - an answer has these parts
    data: Path,
    verdict: Verdict,
    refused: tuple[str, ...] = (),
    luck: float = 4.5,
    name: str = BLEND,
    ladder: str | None = None,
) -> None:
    """One final answer, kept by the board's own two writers."""
    said = {rung: Said(rung not in refused) for rung in RUNGS}
    said["luck"] = Said("luck" not in refused, luck, MANY)
    code = ladder or judge_counted.mark()
    judge_final.record(data, name, Final(verdict, refused, 0.5), said, NOW, None, code)
    rungs: dict[str, list[object]] = {n: [s.passed, s.figure, s.mark] for n, s in said.items()}
    judge_results.keep(data, name, verdict.value, rungs, NOW.date(), code)


def _make(root: Path, name: str = BLEND) -> tuple[orders.Order, ...]:
    return judge_ticket.make(name, _door, root, FX)


def _none(root: Path, why: str, name: str = BLEND) -> None:
    with pytest.raises(ValueError, match=f"^{name}: no paper ticket, .*{why}"):
        _make(root, name)
    assert not (root / judge_ticket.TICKETS).exists()


def test_a_paper_trial_buys_one_share_of_each_line_a_pass_buys_at_the_desks_full_size(
    tmp_path: Path,
) -> None:
    """The same lines, prices and stops; the shares alone differ, and each is kept once."""
    trial, full = tmp_path / "trial", tmp_path / "full"
    for home in (trial, full):
        _count(home)
    _answer(trial, Verdict.PAPER_TRIAL, ("luck",), 3.2)
    _answer(full, Verdict.PASSED)
    small, whole = _make(trial), _make(full)
    assert _make(trial) == small
    assert [o.quantity for o in small] == [1, 1]
    assert all(o.quantity > 1 for o in whole)
    assert [(o.order_id, o.price, o.stop) for o in small] == [
        (o.order_id, o.price, o.stop) for o in whole
    ]
    rows = (trial / judge_ticket.TICKETS).read_text(encoding="utf-8").splitlines()
    assert [json.loads(r) for r in rows] == [
        {"order": o.order_id, "shares": 1, "tier": "paper trial"} for o in small
    ]


@pytest.mark.parametrize(
    ("verdict", "refused", "luck"),
    [
        (Verdict.REFUSED, ("luck",), 1.99),  #: under the trial's floor
        (Verdict.REFUSED, ("survival",), 4.5),  #: no size keeps it inside the limit
        (Verdict.REFUSED, ("market",), 4.5),
        (Verdict.REFUSED, ("costs",), 4.5),
        (Verdict.UNPROVEN, (), 4.5),
        (Verdict.UNPROVEN, ("luck",), 3.5),
    ],
)
def test_any_other_answer_gets_no_ticket(
    tmp_path: Path, verdict: Verdict, refused: tuple[str, ...], luck: float
) -> None:
    """An older trial beneath it gives none either."""
    _count(tmp_path)
    _answer(tmp_path, Verdict.PAPER_TRIAL, ("luck",), 3.4)
    assert judge_trial.on_trial(tmp_path) == (BLEND,)
    _answer(tmp_path, verdict, refused, luck)
    assert judge_trial.on_trial(tmp_path) == judge_trial.passed(tmp_path) == ()
    _none(tmp_path, "no pass and no trial")


@pytest.mark.parametrize(
    ("refused", "luck"),
    [(("luck",), 2.0), (("survival",), 4.5), (("chance",), 4.5), (("luck", "survival"), 2.5)],
)
def test_luck_and_survival_set_the_size_of_a_paper_trial_and_never_more_than_one_share(
    tmp_path: Path, refused: tuple[str, ...], luck: float
) -> None:
    """His 21 Dec rulings (RB-407 a and b): a strategy they refuse buys one share a line where a
    pass would buy more, and is never told as passed."""
    _count(tmp_path)
    _answer(tmp_path, Verdict.PAPER_TRIAL, refused, luck)
    assert judge_trial.passed(tmp_path) == ()
    assert [o.quantity for o in _make(tmp_path)] == [1, 1]


@pytest.mark.parametrize("verdict", [Verdict.PASSED, Verdict.PAPER_TRIAL])
def test_an_answer_of_a_ladder_changed_since_or_not_counted_is_stale(
    tmp_path: Path, verdict: Verdict
) -> None:
    refused = ("luck",) if verdict is Verdict.PAPER_TRIAL else ()
    _answer(tmp_path, verdict, refused, 3.5)
    _none(tmp_path, "no pass and no trial")  #: never counted
    _count(tmp_path, ["none misses its bands"])
    _none(tmp_path, "no pass and no trial")  #: counted outside its bands
    _count(tmp_path)
    assert _make(tmp_path)
    old = tmp_path / "old"
    _count(old)
    _answer(old, verdict, refused, 3.5, ladder="another ladder")
    _none(old, "no pass and no trial")


def test_a_strategy_never_judged_gets_no_ticket_the_boards_own_four_alike(tmp_path: Path) -> None:
    _count(tmp_path)
    for name in (BLEND, "ema_cross", "no_such_rule"):
        _none(tmp_path, "no pass and no trial", name)


@pytest.mark.parametrize("verdict", [Verdict.PASSED, Verdict.PAPER_TRIAL])
def test_no_ticket_under_a_halt_or_a_no_go_pre_flight(tmp_path: Path, verdict: Verdict) -> None:
    """A halt stops it until it is lifted; the last pre-flight's NO-GO until one is not."""
    _count(tmp_path)
    _answer(tmp_path, verdict, ("luck",) if verdict is Verdict.PAPER_TRIAL else (), 3.5)
    called = halt.call(tmp_path, NOW, "the operator stopped it")
    _none(tmp_path, "a halt is in force: the operator stopped it")
    halt.lift(tmp_path, called, NOW + timedelta(hours=1), "it is over")
    flight = tmp_path / PREFLIGHTS
    flight.write_text("PREFLIGHT Mon 21 Dec: READY. x.\nPREFLIGHT Tue 22 Dec: NO-GO. y.\n")
    _none(tmp_path, "the last pre-flight is NO-GO")
    with flight.open("a") as kept:
        kept.write("PREFLIGHT Wed 23 Dec: READY. the halt after a NO-GO was lifted.\n")
    assert _make(tmp_path)
