"""Every duty of the desk's step failed in turn: the halt, the later duties, the error."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from test_running import OPEN, _desk

from desk import bar_rounds, book, clearance, day, gateway, goflat, placing, rounds, running, watch

ROUNDS = [f"{kind} {venue}" for kind in ("daily", "again", "intraday") for venue in ("LSE", "NYSE")]
READS = ["rounds due", "days owed", "checks kept", "stops rested", "intraday due", "again", "list"]
TABLE: list[tuple[str, type[Exception], list[str]]] = (
    [(read, RuntimeError, []) for read in READS]
    + [(duty, RuntimeError, []) for duty in ("collect", "drill", "check")]
    + [(name, RuntimeError, [*ROUNDS, "record"]) for name in ROUNDS[::2]]
    + [("daily LSE", TimeoutError, ["daily LSE"])]
)


@pytest.mark.parametrize(("failed", "fault", "made"), TABLE)
def test_each_duty_of_a_step_failed_in_turn_leaves_the_halt_called_and_the_rest_made(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    failed: str,
    fault: type[Exception],
    made: list[str],
) -> None:
    """One table for the whole step: whichever duty fails, go flat's halt is called and nothing
    is sold by it; a read, the ledger, the drill or the check failing lets no round go; a round
    failed by a fault of its own leaves every later round and the day's record made; a silent
    broker ends the rounds at once; and the fault is always the step's own error."""
    desk, done = _desk(tmp_path)[0], list[str]()

    def duty(name: str, answer: object = None) -> Mock:
        def call(*_: object, **__: object) -> object:
            if name == failed:
                raise fault(f"{name} failed")
            return answer

        return Mock(side_effect=call)

    def round_(_d: object, _b: object, venue: str, _n: object, *again: object, **_: object) -> None:
        done.append(name := f"{'again' if again else 'daily'} {venue}")
        duty(name)()

    def intraday(_d: object, _b: object, venue: str, *_: object) -> None:
        done.append(name := f"intraday {venue}")
        duty(name)()

    def pending(*args: object) -> object:
        return duty("intraday due" if len(args) > 3 else "rounds due", ["LSE", "NYSE"])()

    ready = gateway.Known(gateway.State.READY, "ready")
    monkeypatch.setattr(gateway, "known", Mock(return_value=ready))
    monkeypatch.setattr(watch, "look", Mock(return_value=watch.Look(OPEN, (), {})))
    monkeypatch.setattr(rounds, "_pending", pending)
    monkeypatch.setattr(rounds, "_again", duty("again", {"LSE": ["ISF"], "NYSE": ["AAPL"]}))
    monkeypatch.setattr(rounds, "_round", round_)
    monkeypatch.setattr(bar_rounds, "_rules", Mock(return_value={"a rule": object()}))
    monkeypatch.setattr(bar_rounds, "_intraday", intraday)
    monkeypatch.setattr(running, "_owed", duty("days owed", [OPEN.date() - timedelta(days=3)]))
    kept = [SimpleNamespace(at=OPEN, found=())]
    monkeypatch.setattr(clearance, "checks", duty("checks kept", kept))
    monkeypatch.setattr(running, "unrested", duty("stops rested", False))
    monkeypatch.setattr(running, "_listed", duty("list", {}))
    monkeypatch.setattr(running, "_collect", duty("collect"))
    monkeypatch.setattr(running, "_stand", duty("drill"))
    monkeypatch.setattr(running, "_clean", duty("check", True))
    monkeypatch.setattr(book, "record_rates", Mock())
    monkeypatch.setattr(day, "publish", Mock(side_effect=lambda *_: done.append("record")))
    cancel, sale = Mock(return_value=()), Mock()
    monkeypatch.setattr(placing.Paper, "cancel", cancel)
    for read in ("holdings", "stops"):  # the book empty, go flat asks what the broker holds
        monkeypatch.setattr(placing.Paper, read, Mock(return_value=()))
    monkeypatch.setattr(book, "send", sale)
    (tmp_path / goflat.FLAG).touch()

    with pytest.raises(fault, match=f"{failed} failed"):  # the fault is still the step's own
        running.step(desk, OPEN)

    assert goflat.called(tmp_path), f"{failed} failed and go flat's halt was not called"
    assert not sale.called, f"{failed} failed and go flat sold on that step"
    assert done == made, f"{failed} failed ({fault.__name__}): {done} were made, not {made}"
