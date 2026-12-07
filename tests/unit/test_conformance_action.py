"""The two sides of a conformance step must name the same action, judged on fills (not the
broker's status words), and the pretend side is priced at the real stop's fill."""

from __future__ import annotations

from pathlib import Path

import pytest
from test_conformance import ID, MON, PRETEND, _plan, _run, _world

from desk import conformance, ended
from desk import conformance_parts as parts
from desk.broker import Pretend

RESTS = "the desk's side rests none, the zoo's none"  # what a bare share reads
SIZE = 425  # the shares the pretend stop sells at his pot of 234,000 (a fifth, at 110 a share)

TAPE = (  # step 5 of the 16 November US tape, sized at his pot (18 shares then): fill and reason
    f"done; fills: {ID.format(3)}-stop -{SIZE} at 159.13; held: none; stops: none",
    f"{ID.format(3)}-stop: Cancelled by Trader",
)


def test_the_pretend_side_is_priced_at_the_real_stop_fill_and_a_sale_by_hand_differs() -> None:
    real, _ = TAPE
    assert ended.action(real, "") == ended.action(PRETEND["the stop triggered"], "")
    assert ended.action(PRETEND["a refusal"], "") == "no fill"
    by_hand = real.replace(f"-stop -{SIZE}", f" -{SIZE - 2}")  # not under the stop name
    assert ended.action(by_hand, "") != ended.action(PRETEND["the stop triggered"], "")


def test_fills_of_one_order_are_one_action_of_its_total_and_kind_and_size_still_differ() -> None:
    one = f"done; fills: {ID.format(1)} -195 at 9.1; held: none"
    parts = "done; fills: " + ", ".join(f"{ID.format(1)} {n} at 9.1" for n in (-7, -7, -181))
    assert ended.action(parts, "") == ended.action(one, "")  # the 09:01 rows
    short = parts.replace("-181", "-180")
    assert ended.action(short, "") != ended.action(one, "")
    assert ended.action(one.replace("-195", "+195"), "") != ended.action(one, "")
    stop = f"fills: {ID.format(3)}-stop -{SIZE} at 159.13; held: none"
    sold = f"{ID.format(3)}-stop: Cancelled by Trader"
    assert ended.action(stop, sold) != ended.action(stop, "")


def test_a_stop_filled_though_the_runs_own_swap_cancelled_the_old_one_passes_with_the_words_kept(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _world(monkeypatch)  # 17 November 15:05 US: -16 at the stop, "Cancelled by Trader" beside it
    swapped = {f"{ID.format(3)}-stop": "Cancelled by Trader"}
    monkeypatch.setattr(conformance, "reasons", lambda _door: swapped)
    assert _run(tmp_path, MON, "london") == 0
    assert "Cancelled by Trader" in next(tmp_path.rglob("trades-*.csv")).read_text()


def test_a_stop_that_rests_unsold_at_the_real_broker_rests_at_the_pretend_one_and_the_run_passes(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _world(monkeypatch)  # London, 16 November 13:57: the stop put above the market was not sold
    name = f"{ID.format(3)}-stop"
    monkeypatch.setattr(
        conformance, "_raised", lambda *_: lambda _: conformance.STILL.format(name, 30)
    )
    assert _run(tmp_path, MON, "london") == 0


def test_a_run_buys_a_zoo_line_under_a_desk_side_stop_and_restops_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run = _plan(monkeypatch)  # IDTL, 4 Dec: a share's stop on the desk's side, then moved
    assert run.guarded.quantity == 1 and run.guarded.stop < run.restop < run.guarded.price
    said = conformance.pretend(run)[parts.RESTOP_STEP]
    assert f"{ID.format(4)} +1 at 110" in said and f"{ID.format(5)} -1 at 110" in said
    assert f"restopped to {run.restop}: the desk's side rests VUAG 1, the zoo's none" in said
    monkeypatch.setattr(Pretend, "restop", lambda self, symbol, *_: self.cancel_stop(symbol))
    lost = conformance.pretend(run)[parts.RESTOP_STEP]  # a restop that left the share bare
    assert lost == f"{parts.FAILED}ValueError: VUAG: after the restop {RESTS}"
