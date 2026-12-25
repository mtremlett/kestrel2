"""The order test proves at the paper broker that the desk's own recovery puts back a stop gone."""

from __future__ import annotations

import pytest
from test_conformance import FX, HOME, ISF, MON, SPY, STAMP, VUAG, _fetch, _store

from desk import conformance
from desk import conformance_parts as parts

RESTORED = "a stop gone missing, put back by the desk's own recovery"


def test_a_stop_cancelled_under_a_held_share_is_put_back_by_the_desks_own_recovery(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _store(monkeypatch, _fetch)
    lines = ([ISF, VUAG], SPY, MON.date(), FX, STAMP, HOME)
    for seed in range(12):
        run = conformance.plan(*lines, seed=seed)
        steps = [name for name, _ in parts._steps(run)]
        assert RESTORED in steps, f"seed {seed}: no step proves a missing stop put back: {steps}"
        at = steps.index
        assert at(parts.FIRST) < at(RESTORED) < at(parts.SALE), steps  # a held share, its stop
        said = conformance.pretend(run)
        assert "put back at" in said[RESTORED], said[RESTORED]
        assert not [n for n, v in said.items() if v.startswith(conformance.FAILED)], said
        assert said[steps[-1]].endswith("held: none; stops: none")  # the account as found
