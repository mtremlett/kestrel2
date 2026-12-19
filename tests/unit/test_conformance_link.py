"""A conformance run that loses its link after sending its limit order."""

from __future__ import annotations

from pathlib import Path

import pytest
from test_conformance import (
    FX,
    HOME,
    ID,
    ISF,
    MON,
    SPY,
    STAMP,
    VUAG,
    _fetch,
    _market,
    _plan,
    _pretend,
    _store,
)

from desk import book, conformance
from desk import conformance_parts as parts
from desk.broker import Disconnected
from desk.orders import Order


def test_a_cancel_that_took_effect_before_the_link_broke_is_skipped_never_failed(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _store(monkeypatch, _fetch)
    lines = ([ISF, VUAG], SPY, MON.date(), FX, STAMP, HOME)
    run = next(r for r in (conformance.plan(*lines, seed=s) for s in range(12)) if r.rest)
    assert run.rest is not None
    broker, dropped = _market(run, *{VUAG, run.rest.line}), list[int]()
    cancel = broker.cancel

    def after_effect() -> tuple[str, ...]:
        if not dropped:  # the broker cancelled, then the link broke before its answer
            dropped.append(1)
            cancel()
            raise Disconnected("2157")
        return tuple(cancel())

    monkeypatch.setattr(broker, "cancel", after_effect)
    said = dict[str, str]()
    side = conformance.Side(tmp_path, broker, lambda: (), lambda _: None)
    assert conformance.live(side, run, said.__setitem__) == [parts.UNFILLED_LIMIT]
    assert said[parts.UNFILLED_LIMIT].startswith(parts.SKIPPED)
    assert f"{run.rest.order_id} no longer working" in said[parts.UNFILLED_LIMIT]
    assert not [n for n, v in said.items() if v.startswith(conformance.FAILED)]
    assert broker.working() == ()


def test_a_step_that_fails_is_named_and_the_account_is_still_put_back(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # the stop put above the market never sells: the run says so, and its last step sells
    run, said = _plan(monkeypatch), dict[str, str]()
    broker, shares = _market(run, VUAG), run.second.quantity

    def stuck(order: Order) -> None:
        raise TimeoutError(f"{order.order_id}-stop: it has not sold")

    side = conformance.Side(tmp_path, broker, lambda: (), stuck)
    assert conformance.live(side, run, said.__setitem__) == ["the stop triggered"]
    assert (
        said["a refusal"] == _pretend(shares)["a refusal"]
    )  # refused by the gate: sent to no broker
    assert said["the stop triggered"] == (
        f"FAILED, TimeoutError: {ID.format(3)}-stop: it has not sold"
        + parts.SILENCE_AT.format("the stop triggered", "VUAG")
    )
    assert said["the account left as found"] == (
        f"{ID.format(9)}: {shares} of {shares} shares done; "
        f"fills: {ID.format(9)} -{shares} at 110; held: none; stops: none"
    )
    assert (broker.holdings(), broker.stops(), book.positions(tmp_path)) == ((), (), {})
    assert not any("SPY" in sent for sent in broker.submitted())
