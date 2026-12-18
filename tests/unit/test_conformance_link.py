"""A conformance run that loses its link after sending its limit order."""

from __future__ import annotations

from pathlib import Path

import pytest
from test_conformance import FX, HOME, ISF, MON, SPY, STAMP, VUAG, _fetch, _market, _store

from desk import conformance
from desk import conformance_parts as parts
from desk.broker import Disconnected


def test_a_link_lost_after_the_limit_was_sent_cancels_it_when_the_link_is_back_and_the_run_ends_clean(  # noqa: E501 the card names this check
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # 18 Dec 20:55: the US run lost its link after its MU limit was sent; the limit stayed working
    _store(monkeypatch, _fetch)
    lines = ([ISF, VUAG], SPY, MON.date(), FX, STAMP, HOME)
    run = next(r for r in (conformance.plan(*lines, seed=s) for s in range(12)) if r.rest)
    rest = run.rest
    assert rest is not None
    broker, dropped = _market(run, *{VUAG, rest.line}), list[str]()
    cancel = broker.cancel

    def lost_once() -> tuple[str, ...]:
        if not dropped:  # the link drops once, just after the limit was sent
            dropped.append("2157")
            raise Disconnected("2157: Sec-def data farm connection is broken")
        return tuple(cancel())

    monkeypatch.setattr(broker, "cancel", lost_once)
    said = dict[str, str]()
    side = conformance.Side(tmp_path, broker, lambda: (), lambda _: None)
    assert conformance.live(side, run, said.__setitem__) == [parts.UNFILLED_LIMIT]
    assert said[parts.UNFILLED_LIMIT].startswith(parts.SKIPPED)
    assert f"{rest.order_id} cancelled" in said[parts.UNFILLED_LIMIT]  # the cancel said
    assert not [n for n, v in said.items() if v.startswith(conformance.FAILED)]
    assert (broker.working(), broker.stops(), broker.holdings()) == ((), (), ())


def test_a_retried_cancel_that_names_no_limit_is_a_failed_step_never_called_cancelled(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _store(monkeypatch, _fetch)
    lines = ([ISF, VUAG], SPY, MON.date(), FX, STAMP, HOME)
    run = next(r for r in (conformance.plan(*lines, seed=s) for s in range(12)) if r.rest)
    assert run.rest is not None
    broker, calls = _market(run, *{VUAG, run.rest.line}), list[int]()
    cancel = broker.cancel

    def silent() -> tuple[str, ...]:
        calls.append(1)
        if len(calls) == 1:
            raise Disconnected("2157")
        return ()  # the broker has not resynced: it names nothing

    monkeypatch.setattr(broker, "cancel", silent)
    said = dict[str, str]()
    side = conformance.Side(tmp_path, broker, lambda: (), lambda _: None)
    assert parts.UNFILLED_LIMIT in conformance.live(side, run, said.__setitem__)
    assert said[parts.UNFILLED_LIMIT].startswith(conformance.FAILED)
    assert "cancelled" not in said[parts.UNFILLED_LIMIT].split("; ")[0]
    monkeypatch.setattr(broker, "cancel", cancel)
