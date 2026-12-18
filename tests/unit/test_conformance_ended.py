"""The limit the broker itself ended: seen gone, never failed on the desk's empty cancel."""

from __future__ import annotations

from pathlib import Path

import pytest
from test_conformance import FX, HOME, ISF, MON, SPY, STAMP, VUAG, _fetch, _store

from desk import conformance
from desk import conformance_parts as parts


def test_a_limit_the_broker_itself_ended_unfilled_is_seen_gone_though_the_desks_cancel_names_nothing(  # noqa: E501 the card names this check
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _store(monkeypatch, _fetch)
    lines = ([ISF, VUAG], SPY, MON.date(), FX, STAMP, HOME)
    run = next(r for r in (conformance.plan(*lines, seed=s) for s in range(12)) if r.rest)
    rest = run.rest
    assert rest is not None
    ref = rest.order_id
    ended = (
        f"{ref}: 0 of 1 shares done ({ref}: the broker says Cancelled, "
        "0 shares filled and 1 not; its fills today come to 0 shares)"
    )
    working = f"{ref}: 0 of 1 shares done ({ref}: working, none filled yet)"

    class Quiet:
        def cancel(self) -> tuple[str, ...]:
            return ()

    side = conformance.Side(tmp_path, Quiet(), lambda: (), lambda _: None)  # type: ignore[arg-type]
    monkeypatch.setattr(parts, "_send", lambda _side, _order: ended)
    assert parts._limit(side, run).endswith("cancelled and seen gone")
    monkeypatch.setattr(parts, "_send", lambda _side, _order: working)
    with pytest.raises(ValueError, match="its cancel named"):
        parts._limit(side, run)
