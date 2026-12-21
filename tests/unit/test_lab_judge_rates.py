"""The whole ladder's frozen bands (rungs-judge-ladder-passes-true-edges-at-frozen-rates)."""

import pytest

from lab import judge_final, judge_rates
from lab.judge_final import Final, Said, Verdict


def _at_measured(job: tuple[str, int]) -> Final:
    """A planted answer on a fresh seed, each kind passing and reaching the trial as measured."""
    kind, seed = job
    passed, better = judge_rates.MEASURED[kind]
    i = seed - judge_rates.FRESH_SEEDS.start
    if i < passed:
        return Final(Verdict.PASSED, (), 0.3)
    if i < better:
        return Final(Verdict.PAPER_TRIAL, ("walk",), 0.3)
    return Final(Verdict.REFUSED, ("luck",), None)


def test_a_planted_true_edge_passes_as_often_as_the_frozen_bands_say_at_each_size(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    #: safety: no edge and a ride reach the trial in none of 200, and the counts fall as the edge
    #: falls; each band is its count two binomial spreads either side
    bands, measured = judge_rates.BANDS, judge_rates.MEASURED
    assert {k: s for k, (s, _) in judge_rates.RATE_KINDS.items()} == {
        "edge-1.0": 1.0,
        "edge-0.7": 0.7,
        "edge-0.4": 0.4,
        "none": 0.0,
        "ride": 0.0,
    } and judge_rates.RATE_KINDS["ride"][1]
    assert bands["none"] == bands["ride"] == ((0, 0), (0, 0))
    edges = [measured[f"edge-{e}"] for e in (1.0, 0.7, 0.4)]
    assert all(a[i] > b[i] for a, b in zip(edges, edges[1:], strict=False) for i in (0, 1))
    assert bands["edge-1.0"] == ((152, 174), (190, 200)) and bands["edge-0.4"][0] == (3, 15)
    #: the deep count asks every fresh seed, none measured, and counts as measured are inside
    seen: list[tuple[str, int]] = []

    def asked(_: object, jobs: list[tuple[str, int]]) -> list[Final]:
        seen.extend(jobs)
        return [_at_measured(job) for job in jobs]

    finals = judge_rates.counted(mapper=asked)
    assert {s for _, s in seen} == set(range(200, 400)) and judge_rates.missed(finals) == []
    told = list(judge_rates.tell(finals))
    assert told[0] == (
        "edge-1.0: passed 163, paper trial 32, refused 5 of 200; refusals by rung: walk 32, luck 5"
    )
    #: the market rung loosened, the real ladder lets a ride of the market through: red
    monkeypatch.setattr(judge_final, "market_of", lambda _: Said(True))
    monkeypatch.setattr(judge_final, "_trades", lambda _: 225)  #: luck alone refuses a lone buy
    loose = judge_rates.one(("ride", 200))
    assert loose.verdict is not Verdict.REFUSED
    #: one no-edge strategy reaching the trial, never passing, is a miss of its own
    trial = Final(Verdict.PAPER_TRIAL, ("luck",), 0.3)
    assert judge_rates.missed({**finals, "none": (trial, *finals["none"][1:])}) == [
        "none misses its bands: passed 0 (frozen 0-0), trial or better 1 (frozen 0-0) of 200, "
        "refused most by luck"
    ]
    finals["ride"] = (loose, *finals["ride"][1:])
    #: a size short of its band names the rung that refused it most; a short count is a miss
    finals["edge-0.4"] = tuple(Final(Verdict.REFUSED, ("walk",), None) for _ in range(200))
    finals["none"] = finals["none"][:199]
    assert [m.split(" misses")[0] for m in judge_rates.missed(finals)] == [
        "edge-0.4",
        "none",
        "ride",
    ]
    assert "passed 0 (frozen 3-15)" in judge_rates.missed(finals)[0]
    assert judge_rates.missed(finals)[0].endswith("refused most by walk")
