"""The paper bench's door (his 22 Dec yes): data checks, a gain after plain costs, luck 2.0 and
market 1.5 put a strategy on paper at one share, UNPROVEN; every other rung is told, never
refusing."""

from __future__ import annotations

from collections.abc import Sequence

from lab import judge_bench, judge_counted


def _rungs(**changed: Sequence[object]) -> dict[str, Sequence[object]]:
    """A kept answer of every landed rung (yes or no, figure, mark), luck and market under their
    own marks and over the bench's."""
    rungs: dict[str, Sequence[object]] = {n: [True, None, None] for n in judge_counted.landed()}
    rungs["luck"] = [False, 2.0, 3.16]
    rungs["market"] = [False, 1.5, 2.0]
    return rungs | changed


def test_the_bench_takes_a_strategy_on_its_data_gain_luck_and_market_and_tells_every_other_rung() -> (  # noqa: E501 - the check is named by the card
    None
):
    """Refused by five rungs at their own marks, it is on the bench with each told beside it; a
    failed data check, no gain, a low or a missing figure keeps it off, named; always UNPROVEN."""
    no = [False, 1.0, 3.16]
    told = _rungs(walk=no, survival=no, years=no, crash=[False, 0.25, 0.2])
    on = judge_bench.read(told, 0.4)
    assert on.on and on.why == ()
    assert on.label == "UNPROVEN"
    assert on.told == ("crash", "luck", "market", "survival", "walk", "years")
    for check in ("span", "alive", "command", "stress"):
        off = judge_bench.read(_rungs(**{check: [False, None, None]}), 0.4)
        assert (off.on, off.why, off.label) == (False, (check,), "UNPROVEN")
    for gain in (0.0, -0.1, None):
        assert judge_bench.read(_rungs(), gain).why == ("gain",)
    for figure in (1.99, None):
        assert judge_bench.read(_rungs(luck=[False, figure, 3.16]), 0.4).why == ("luck",)
    for figure in (1.49, None):
        low = judge_bench.read(_rungs(market=[False, figure, 2.0]), 0.4)
        assert (low.on, low.why) == (False, ("market",))
