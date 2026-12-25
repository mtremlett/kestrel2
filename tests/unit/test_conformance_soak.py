"""The conformance soak: a round of one share, many a day, each its own line."""

from __future__ import annotations

import csv
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from test_conformance import (
    FX,
    HOME,
    ISF,
    MON,
    SPY,
    STAMP,
    VUAG,
    _desk,
    _plan,
    _run,
    _run_soak,
    _today,
    _world,
)

from desk import bars, conformance, conformance_tape, paper
from desk.orders import Refused
from desk.spans import Five


def test_the_tape_keeps_no_copy_of_the_runs_moved_holding_check() -> None:
    assert not hasattr(conformance_tape, "moved")
    assert hasattr(conformance, "_moved")


def test_two_rounds_of_a_day_send_distinct_ids_and_both_are_recorded_and_a_desk_round_refuses(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _world(monkeypatch)
    assert _run_soak(tmp_path, MON, "london") == 0
    monkeypatch.setattr(conformance_tape, "ORDER_CODE", "changed")  # so a second run is owed
    _run_soak(tmp_path, MON + timedelta(hours=1), "london")
    first, second = sorted(
        (tmp_path / "conformance").glob("[tf]*-london-*.csv"), key=lambda x: x.name.split("-", 2)[2]
    )
    ids = [path.read_text(encoding="utf-8") for path in (first, second)]
    assert "conf1lse1005" in ids[0] and "conf1lse1105" in ids[1]
    assert "conf1lse1105" not in ids[0] and "conf1lse1005" not in ids[1]
    assert _run_soak(tmp_path, MON.replace(hour=8, minute=10), "london") == 0
    assert "a desk round runs 08:00-08:30" in capsys.readouterr().out.splitlines()[-1]
    with (tmp_path / "conformance" / conformance_tape.LEDGER).open(encoding="utf-8") as kept:
        rows = list(csv.reader(kept))
    assert [row[0] for row in rows[1:]][:2] == [
        MON.isoformat(),
        (MON + timedelta(hours=1)).isoformat(),
    ]
    assert len(rows) == 4 and tuple(rows[0]) == conformance_tape.HEAD
    assert rows[1][2].endswith(f"Its line drawn by seed {int(MON.timestamp())}.")


def test_a_seed_draws_the_same_line_again_and_its_draws_reach_every_plain_line(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run = _plan(monkeypatch)  #: no seed: the line that traded the most money, VUAG
    drawn = {
        s: conformance.plan([ISF, VUAG], SPY, MON.date(), FX, STAMP, HOME, seed=s)
        for s in range(12)
    }
    assert {plan.second.line for plan in drawn.values()} == {ISF, VUAG}
    assert drawn[7] == conformance.plan([VUAG, ISF], SPY, MON.date(), FX, STAMP, HOME, seed=7)
    assert run.second.line == VUAG


def test_a_line_trading_under_its_sized_stop_is_never_drawn(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """IB1T, 3 Dec: sized at the session-before close, its stop 4.109940 sat over its live 4.0324,
    so the run's own buy was refused (or, unseen, sold at once). Such a line is never drawn: the
    plan draws another, and with none left it names the one refusal."""
    run = _plan(monkeypatch)  #: VUAG traded the most money; its stop is 99, from Friday's 110
    under = Five(MON.replace(minute=0), *(Decimal(98),) * 4, 1)  #: VUAG now trades at 98

    def store(_path: Path, line: object, _since: object, _until: object) -> tuple[Five, ...]:
        return (under,) if line == VUAG else _today(line)  # type: ignore[arg-type]

    monkeypatch.setattr(bars, "five", store)
    drawn = conformance.plan([ISF, VUAG], SPY, MON.date(), FX, STAMP, HOME)
    assert run.second.line == VUAG and drawn.second.line == ISF
    for seed in range(12):
        plan = conformance.plan([ISF, VUAG], SPY, MON.date(), FX, STAMP, HOME, seed=seed)
        assert plan.second.line == ISF
    with pytest.raises(Refused, match="VUAG trades at 98, at or under the stop of 99"):
        conformance.plan([VUAG], SPY, MON.date(), FX, STAMP, HOME)


def test_a_line_the_zoo_has_an_order_on_is_the_desks_side_and_busy(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # 7 Dec 18:57-19:16, VHYG: the zoo's own stop (client 224) was never the desk's side
    broker = _world(monkeypatch)
    monkeypatch.setattr(paper, "whole", _desk(holds=False, client=paper.ZOO_CLIENT))
    assert _run(tmp_path, MON, "london") == 0
    assert "on ISF" in capsys.readouterr().out  # the zoo's line is busy: the run trades another
    assert all(i.endswith("-ISF") for i in broker.submitted())


def test_a_market_whose_every_plain_line_the_desk_holds_is_nothing_done_never_a_failed_run(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    broker = _world(monkeypatch)
    both = tuple(paper.Holding("DU1", x.symbol, "STK", "GBP", Decimal(5)) for x in (ISF, VUAG))
    monkeypatch.setattr(paper, "whole", lambda _door: paper.Account(both, ()))
    assert _run_soak(tmp_path, MON, "london") == 1  #: a run it could not make is a failed run
    said = capsys.readouterr().out
    assert "CONFORMANCE london: nothing done, every plain line of the market is the desk's" in said
    assert (broker.submitted(), list(tmp_path.glob("conformance/trades-*"))) == ((), [])
    assert conformance_tape.streaks(tmp_path / "conformance")["london"].fault is not None
