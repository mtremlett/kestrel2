"""The two sides of a conformance step must name the same action, judged on fills (not the
broker's status words), and the pretend side is priced at the real stop's fill."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest
from test_conformance import ID, MON, _plan, _pretend, _run, _world

from desk import conformance, conformance_parts, ended
from desk.orders import is_zoo

SIZE = 425  # the shares the pretend stop sells at his pot of 234,000 (a fifth, at 110 a share)

TAPE = (  # step 5 of the 16 November US tape, sized at his pot (18 shares then): fill and reason
    f"done; fills: {ID.format(3)}-stop -{SIZE} at 159.13; held: none; stops: none",
    f"{ID.format(3)}-stop: Cancelled by Trader",
)


def test_the_pretend_side_is_priced_at_the_real_stop_fill_and_a_sale_by_hand_differs() -> None:
    real, _ = TAPE
    assert ended.action(real, "") == ended.action(_pretend(SIZE)["the stop triggered"], "")
    assert ended.action(_pretend(SIZE)["a refusal"], "") == "no fill"
    by_hand = real.replace(f"-stop -{SIZE}", f" -{SIZE - 2}")  # not under the stop name
    assert ended.action(by_hand, "") != ended.action(_pretend(SIZE)["the stop triggered"], "")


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


def test_a_run_plans_a_zoo_buy_and_the_pretend_says_its_stop_moved_and_sold(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A zoo rule's buy and its stop's move to a lower level, then its sale: the pretend's words
    of both steps, which the real run must meet (the stop's side is driven by the restop test)."""
    run = _plan(monkeypatch)
    assert is_zoo(run.zoo.order_id) and run.zoo.quantity == 1
    said = conformance.pretend(run)
    bought = next(v for k, v in said.items() if k.startswith("a zoo buy"))
    moved = next(v for k, v in said.items() if k.startswith("its stop moved"))
    assert f"{run.zoo.order_id} +1" in bought and "held: VUAG 1; stops: VUAG 1" in bought
    assert "stop moved to 98.01; " in moved and moved.endswith("held: none; stops: none")


class _Stops:
    """A broker whose stops rest on the sides given; a move may lose the stop it moves."""

    def __init__(self, rests: tuple[int, ...], loses: bool) -> None:
        self.rests, self.loses = rests, loses
        self.moved: tuple[Decimal, bool] | None = None

    def sides(self) -> tuple[tuple[tuple[str, int], ...], ...]:
        return tuple((("VUAG", 1),) if n in self.rests else () for n in (0, 1))

    def restop(self, _symbol: str, level: Decimal, zoo: bool = False) -> None:
        self.moved = (level, zoo)
        self.rests = () if self.loses else self.rests


@pytest.mark.parametrize(("rests", "zoo"), [((0,), False), ((1,), True)])
def test_a_run_buys_a_zoo_line_under_a_desk_side_stop_and_restops_it(
    monkeypatch: pytest.MonkeyPatch, rests: tuple[int, ...], zoo: bool
) -> None:
    """The stop is moved on the desk's side as at IDTL, or the zoo's; one lost in the move, or
    resting on no side, raises, so the step cannot pass on the sale's words alone."""
    run = _plan(monkeypatch)
    monkeypatch.setattr(conformance_parts, "_send", lambda _side, _order: "sold")
    kept = _Stops(rests, loses=False)
    said = conformance_parts._restop(SimpleNamespace(broker=kept), run)  # type: ignore[arg-type]
    assert (said, kept.moved) == ("stop moved to 98.01; sold", (Decimal("98.01"), zoo))
    for bad in (_Stops(rests, loses=True), _Stops((), loses=False)):
        with pytest.raises(ValueError, match="lost in its move|no stop rests"):
            conformance_parts._restop(SimpleNamespace(broker=bad), run)  # type: ignore[arg-type]


def test_a_stop_that_rests_unsold_at_the_real_broker_rests_at_the_pretend_one_and_the_run_passes(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _world(monkeypatch)  # London, 16 November 13:57: the stop put above the market was not sold
    name = f"{ID.format(3)}-stop"
    monkeypatch.setattr(
        conformance, "_raised", lambda *_: lambda _: conformance.STILL.format(name, 30)
    )
    assert _run(tmp_path, MON, "london") == 0
