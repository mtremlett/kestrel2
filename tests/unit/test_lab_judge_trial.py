"""RB-382: a paper trial by a strategy's own merit gets a ticket of one share a line; no other
answer short of a pass gets one, and nothing does under a halt or a NO-GO pre-flight."""

from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from last_year import answered

from desk import halt, orders
from desk.command import CAPITAL, PREFLIGHTS
from desk.grimes import GRIMES
from desk.lines import TAG, Line
from desk.store import Bar
from lab import (
    feasibility,
    history_bars,
    judge_counted,
    judge_final,
    judge_results,
    judge_ticket,
    judge_trial,
    ladder,
    promotion,
)
from lab import judge_board as jb
from lab.judge_final import Final, Said, Verdict

BLEND, FX, NOW = "trend blend", Decimal("0.8"), datetime(2026, 12, 21, 20, tzinfo=UTC)
AFTER = datetime(2026, 10, 24, 2, tzinfo=UTC)  #: the night after the planted year's last session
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
    size: float | None = 0.5,
) -> None:
    """One final answer, kept by the board's own two writers."""
    said = {rung: Said(rung not in refused) for rung in RUNGS}
    said["luck"] = Said("luck" not in refused, luck, MANY)
    code = ladder or judge_counted.mark()
    judge_final.record(data, name, Final(verdict, refused, size), said, NOW, None, code)
    rungs: dict[str, list[object]] = {n: [s.passed, s.figure, s.mark] for n, s in said.items()}
    judge_results.keep(data, name, verdict.value, rungs, NOW.date(), code)


def _make(root: Path, name: str = BLEND) -> tuple[orders.Order, ...]:
    return judge_ticket.make(name, _door, root, FX, now=AFTER)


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
    unseen = _make(full)  #: passed, its last year not seen: the trial's one share a line
    assert [o.quantity for o in unseen] == [1, 1]
    full = tmp_path / "whole"
    _count(full)
    _answer(full, Verdict.PASSED)
    answered(full, BLEND)
    small, whole = _make(trial), _make(full)
    assert _make(trial) == small
    assert [o.quantity for o in small] == [1, 1]
    assert all(o.quantity > 1 for o in whole)
    assert [(o.order_id, o.price, o.stop) for o in small] == [
        (o.order_id, o.price, o.stop) for o in whole
    ]
    rows = (trial / judge_ticket.TICKETS).read_text(encoding="utf-8").splitlines()
    assert [json.loads(r) for r in rows] == [
        {"order": o.order_id, "shares": 1, "tier": "paper trial", "evidence": "UNPROVEN"}
        for o in small
    ]


def test_a_month_end_form_kept_as_passed_or_on_trial_gets_no_ticket_no_look_and_no_place(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Its row is kept (ladder step 4), and it still counts only as its daily strategy."""
    month = f"{BLEND} at month ends"
    for verdict in (Verdict.PASSED, Verdict.PAPER_TRIAL):
        home = tmp_path / verdict.value
        _count(home)
        _answer(home, verdict, name=month)
        assert judge_results.newest(home)[month]["verdict"] == verdict.value
        assert judge_trial.sound(home) == {} and judge_trial.on_trial(home) == ()
        _none(home, "no pass and no trial", month)
        with pytest.raises(ValueError, match="has not passed it"):
            judge_trial.open_last_year(home, month, NOW, lambda _: None)
        feasibility.main({"KESTREL2_DATA": str(home)}, [])
        assert "none passed, 0 of 3" in capsys.readouterr().out
    plan = f"{{incubate: {month}; declared: 2026-12-24; fall: 0.1; losers: 5}}"
    with pytest.raises(ValueError, match="only its daily strategy"):
        promotion.on_trial(plan, home)


@pytest.mark.parametrize(
    ("verdict", "refused", "luck"),
    [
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


@pytest.mark.parametrize("name", sorted(GRIMES))
def test_a_machinery_test_the_board_passes_is_shown_and_never_promoted_ticketed_or_counted(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], name: str
) -> None:
    """His 22 Nov ruling, "never A-GATE, never promoted": a pass and a trial of any of Grimes's ten
    are kept and shown with the label, and refused by name with it at every door to paper."""
    _count(tmp_path)
    plan = f"{{graduate: {name}; declared: 2026-12-20; fall: 100; losers: 5}}"
    for verdict, refused in ((Verdict.PASSED, ()), (Verdict.PAPER_TRIAL, ("luck",))):
        _answer(tmp_path, verdict, refused, name=name)
        assert judge_trial.passed(tmp_path) == judge_trial.on_trial(tmp_path) == ()
        _none(tmp_path, "machinery test, not evidence", name)
        with pytest.raises(ValueError, match=f"^{name}: never promoted, machinery test"):
            promotion.graduates(plan, tmp_path)
        with pytest.raises(ValueError, match=f"^{name}: never promoted, machinery test"):
            promotion.on_trial(plan.replace("graduate", "incubate"), tmp_path)
        assert judge_results.main([name], tmp_path) == 0
        shown = capsys.readouterr().out
        assert shown.startswith(f"{name}: UNVALIDATED, answered {verdict.value.upper()}")
        assert shown.endswith("; machinery test, not evidence\n")
    _answer(tmp_path, Verdict.PASSED, name=name)
    kill = promotion.Kill(Decimal(100), 5)
    with pytest.raises(ValueError, match=f"^{name}: never promoted, machinery test"):
        promotion.Judged(name, date(2026, 12, 20), kill)
    assert name not in promotion.JUDGEABLE
    assert feasibility.main({"KESTREL2_DATA": str(tmp_path)}, []) == 0
    assert "none passed" in capsys.readouterr().out


def test_only_the_best_trials_by_luck_figure_run_at_once(tmp_path: Path) -> None:
    """With the tighter door (O734), a cap on how many paper trials run, best first."""
    _count(tmp_path)
    names = [f"rule {n}" for n in range(judge_trial.MOST_TRIALS + 2)]
    for n, name in enumerate(names):
        _answer(tmp_path, Verdict.PAPER_TRIAL, ("luck",), judge_trial.OWN_MARK + n / 100, name)
    assert judge_trial.on_trial(tmp_path) == tuple(reversed(names))[: judge_trial.MOST_TRIALS]


def test_a_trial_that_may_have_no_ticket_takes_no_strategys_place(tmp_path: Path) -> None:
    """28 Dec: g2715, best by luck, buys at a close the desk cannot, and took a place."""
    _count(tmp_path)
    names = [f"rule {n}" for n in range(judge_trial.MOST_TRIALS + 2)]
    for n, name in enumerate([*names, "g2715"]):
        _answer(tmp_path, Verdict.PAPER_TRIAL, ("luck",), judge_trial.OWN_MARK + n / 100, name)
    best = tuple(reversed(names))[: judge_trial.MOST_TRIALS]
    assert judge_trial.on_trial(tmp_path) == ("g2715", *best)


@pytest.mark.parametrize("refused", [("luck",), ("survival",), ("walk",), ("luck", "survival")])
def test_every_paper_trial_gets_a_ticket_whatever_refused_it_real_money(
    tmp_path: Path, refused: tuple[str, ...]
) -> None:
    """His 23 Dec yes (O738): the paper door's own tests are the judge's, not the ticket's."""
    _count(tmp_path)
    _answer(tmp_path, Verdict.PAPER_TRIAL, refused, 1.2)
    assert judge_trial.on_trial(tmp_path) == (BLEND,)


@pytest.mark.parametrize("size", [1.0, 0.25, 0.05])
def test_no_order_of_a_strategy_is_ever_bigger_than_the_size_it_was_judged_at(
    tmp_path: Path, size: float
) -> None:
    """His 23 Dec (O738): the crash is read at that size, so no buy may use more of the account."""
    _count(tmp_path)
    _answer(tmp_path, Verdict.PASSED, size=size)
    answered(tmp_path, BLEND)
    made = _make(tmp_path)
    assert made and sum(o.quantity * o.price * o.fx for o in made) <= CAPITAL * Decimal(str(size))


def test_an_answer_that_names_no_size_gets_no_ticket_and_a_new_size_is_a_new_answer(
    tmp_path: Path,
) -> None:
    _count(tmp_path)
    _answer(tmp_path, Verdict.PAPER_TRIAL, ("luck",), 3.4)
    assert judge_final.judged_size(tmp_path / judge_final.VERDICTS, BLEND) == 0.5
    _answer(tmp_path, Verdict.PAPER_TRIAL, ("luck",), 3.4, size=None)
    _none(tmp_path, "names no size")


def test_a_window_moved_on_a_year_opens_its_new_last_year_once_and_never_twice(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """One look a window: the first window's opening stays, the next window's is given once."""
    _count(tmp_path)
    _answer(tmp_path, Verdict.PASSED)
    first = ladder.END
    judge_trial.open_last_year(tmp_path, BLEND, NOW)
    with pytest.raises(judge_trial.VaultSeen):
        judge_trial.open_last_year(tmp_path, BLEND, NOW)
    monkeypatch.setattr(ladder, "END", first.replace(year=first.year + 1))
    sealed = history_bars.SEALED_TO
    monkeypatch.setattr(history_bars, "SEALED_TO", sealed.replace(year=sealed.year + 1))
    later = NOW + timedelta(365)
    judge_trial.open_last_year(tmp_path, BLEND, later)
    with pytest.raises(judge_trial.VaultSeen):
        judge_trial.open_last_year(tmp_path, BLEND, later)
    opened = (tmp_path / judge_trial.OPENED).glob("*.json")
    kept = [p for p in opened if not p.name.endswith(judge_trial.YEAR_SAID)]
    ends = sorted(json.loads(p.read_text(encoding="utf-8"))["to"] for p in kept)
    assert ends == [first.isoformat(), ladder.END.isoformat()]
