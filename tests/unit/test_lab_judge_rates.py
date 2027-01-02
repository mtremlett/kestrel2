"""The whole ladder's frozen bands (rungs-judge-ladder-passes-true-edges-at-frozen-rates)."""

import json
import types
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from lab import judge, judge_board_crash, judge_counted, judge_final, judge_rates, judge_strategies
from lab import judge_board as jb
from lab.judge_final import Final, Verdict
from lab.judge_holdings import Holdings
from lab.judge_planted import planted_market


def _at_measured(job: tuple[str, int]) -> Final:
    """A planted answer on a fresh seed, each kind passing and reaching the trial as measured."""
    kind, seed = job
    passed, better = judge_rates.MEASURED[kind]
    i = seed - judge_rates.FRESH_SEEDS.start
    if i < passed:
        return Final(Verdict.PASSED, (), 0.3)
    if i < better:
        return Final(Verdict.PAPER_TRIAL, ("market",), 0.3)
    return Final(Verdict.REFUSED, ("luck",), None)


def test_a_planted_true_edge_passes_as_often_as_the_frozen_bands_say_at_each_size(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    #: safety: no edge passes in none of 200 and a ride in two at most (his 22 Dec); on paper both
    #: are let in as often as counted (O725, O757); and
    #: the counts fall as the edge falls; each band is its count two binomial spreads either side
    bands, measured = judge_rates.BANDS, judge_rates.MEASURED
    assert {k: s for k, (s, _) in judge_rates.RATE_KINDS.items()} == {
        "edge-1.0": 1.0,
        "edge-0.7": 0.7,
        "edge-0.4": 0.4,
        "none": 0.0,
        "ride": 0.0,
    } and judge_rates.RATE_KINDS["ride"][1]
    assert bands["none"] == ((0, 0), (11, 28)) and bands["ride"] == ((0, 0), (0, 0))
    edges = [measured[f"edge-{e}"] for e in (1.0, 0.7, 0.4)]
    assert all(a[i] > b[i] for a, b in zip(edges, edges[1:], strict=False) for i in (0, 1))
    assert bands["edge-1.0"] == ((172, 190), (200, 200))
    assert bands["edge-0.7"] == ((78, 107), (194, 200))
    assert bands["edge-0.4"] == ((4, 18), (130, 157))
    #: the deep count asks every fresh seed, none measured, and counts as measured are inside
    seen: list[tuple[str, int]] = []

    def asked(_: object, jobs: list[tuple[str, int]]) -> list[Final]:
        seen.extend(jobs)
        return [_at_measured(job) for job in jobs]

    finals = judge_rates.counted(mapper=asked)
    assert {s for _, s in seen} == set(range(200, 400)) and judge_rates.missed(finals) == []
    told = list(judge_rates.tell(finals))
    assert told[0] == (
        "edge-1.0: passed 180, paper trial 20, refused 0 of 200; " "refusals by rung: market 20"
    )
    #: the market rung loosened, the real ladder lets a ride of the market through: red
    ride = judge_rates.one(("ride", 204))
    assert ride.verdict is Verdict.REFUSED and ride.refused == (
        "market",
    )  #: O734: a ride is no trial
    monkeypatch.setattr(jb.RUNG_FILES["market"], "holdings", lambda *_: True)
    loose = judge_rates.one(("ride", 204))
    assert loose.verdict is Verdict.PASSED
    #: one no-edge strategy passing for real money is a miss of its own
    (named,) = judge_rates.missed({**finals, "none": (loose, *finals["none"][1:])})
    assert named.startswith("none misses its bands: passed 1 (frozen 0-0), trial or better ")
    finals["ride"] = (loose,) * 3 + finals["ride"][3:]
    #: a size short of its band names the rung that refused it most; a short count is a miss
    finals["edge-0.4"] = tuple(Final(Verdict.REFUSED, ("market",), None) for _ in range(200))
    finals["none"] = finals["none"][:199]
    assert [m.split(" misses")[0] for m in judge_rates.missed(finals)] == [
        "edge-0.4",
        "none",
        "ride",
    ]
    assert "passed 0 (frozen 4-18)" in judge_rates.missed(finals)[0]
    assert judge_rates.missed(finals)[0].endswith("refused most by market")


def test_one_ride_or_one_no_edge_book_passing_real_money_is_red() -> None:
    """His O742: no-skill and market-riding books pass real money 0; on paper no edge is let in as
    counted, one more than that as red."""
    jobs = [(kind, seed) for kind in judge_rates.RATE_KINDS for seed in judge_rates.FRESH_SEEDS]
    said = [_at_measured(job) for job in jobs]
    finals = {k: tuple(s for (n, _), s in zip(jobs, said, strict=True) if n == k) for k, _ in jobs}
    passed, trial = Final(Verdict.PASSED, (), 0.3), Final(Verdict.PAPER_TRIAL, ("luck",), 0.3)
    for got, kind, most in ((passed, "ride", 0), (passed, "none", 0), (trial, "none", 28)):
        no = Final(Verdict.REFUSED, ("luck",), None)
        for n in (most, most + 1):
            rest = finals[kind] if got is passed else (no,) * 200
            red = judge_rates.missed({**finals, kind: (got,) * n + rest[n:]})
            assert [m.split(" misses")[0] for m in red] == [kind] * (n > most), (kind, n)


@pytest.mark.filterwarnings("ignore::pytest.PytestUnhandledThreadExceptionWarning")
def test_the_count_asks_every_rung_the_board_asks_and_a_rung_added_is_counted_or_red(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A planted answer holds every rung of the board, each read off the answer itself; a rung
    added to the board is asked of every planted market at once; one that cannot be asked, or one
    landed that the board leaves out, stops the count by name and is never answered for."""
    said = judge_rates.answered("edge-1.0", 200).said
    assert tuple(said) == tuple(r.name for r in jb.BOARD_RUNGS) and len(said) >= 12
    assert judge_rates.unasked(said) == () and set(said) == set(judge_counted.landed())
    assert judge_rates.one(("edge-1.0", 200)).verdict is Verdict.PASSED
    short = [name for name in said if name != "years"]
    assert judge_rates.unasked(short) == ("years",)
    #: a new rung, refusing everything: the count's own answer is refused by it
    asked: list[Holdings] = []
    added = judge.Rung("added", (("mark", 1.0),), lambda *_: False)
    monkeypatch.setattr(jb, "BOARD_RUNGS", (*jb.BOARD_RUNGS, added))
    assert judge_rates.unasked(said) == ("added",)
    with pytest.raises(NotImplementedError, match="added"):
        judge_rates.one(("edge-1.0", 200))

    def refuses(h: Holdings, _: dict[str, float]) -> bool:
        asked.append(h)
        return False

    monkeypatch.setitem(jb.RUNG_FILES, "added", types.SimpleNamespace(holdings=refuses))
    assert judge_rates.one(("edge-1.0", 200)).refused == ("added",)
    assert [h.name for h in asked] == [judge_rates.ON_BOARD]
    #: a landed rung the board leaves out is refused by name
    monkeypatch.setattr(jb, "BOARD_RUNGS", jb.BOARD_RUNGS[1:-1])
    with pytest.raises(jb.Refused, match="span"):
        judge_rates.one(("edge-1.0", 200))


def test_the_board_is_handed_the_planted_strategy_as_it_was_planted() -> None:
    """The planted line first, whole but for its one fall inside the 2008 crash, held on the days
    it was planted to be held; its book keeps the planted book's days outside the fall; every
    named crash is tested, on New York's own sessions; cash, last, pays next to nothing."""
    market = planted_market(200, 0.7)
    closes, days = judge_rates.on_board("edge-0.7", 200)
    assert closes.shape == (6300, judge_strategies.KINDS) and len(set(days)) == 6300
    crashes = judge_board_crash.named(days)
    assert len(crashes) == 4 and all(c.first > judge_board_crash.WARM for c in crashes)
    book = Holdings(judge_rates.ON_BOARD, closes, days)
    held = book.held()
    assert (held[1:, 0] == market.weights[1:, 0]).all() and not held[:, 1:].any()
    kept = closes[:, 0] / market.closes[:, 0]
    fell = np.flatnonzero(np.diff(kept) < -1e-3)
    assert crashes[0].first < fell[0] and fell[-1] < crashes[0].last
    assert kept[0] == 1 and kept[-1] == pytest.approx(1 - judge_final.CRASH_FALL, abs=1e-3)
    assert held[fell, 0].all(), "the fall is of a held spell"
    gains = book.own_book()[0].returns
    calm = np.setdiff1d(np.arange(2, 6300), np.arange(fell[0], fell[-1] + 2))
    assert gains[calm] == pytest.approx(market.book.returns[calm], abs=3e-4)
    assert 0 < closes[-1, -1] / closes[0, -1] - 1 < 0.02
    ride, _ = judge_rates.on_board("ride", 200)
    assert (ride[:, 0] == judge_final.riding(200).closes[:, 0]).all()


PLANTED_OF = {  # rung -> planted markets it must refuse, and must pass, by its frozen answers
    "span": (20, 5),
    "costs": (200, 200),
    "luck": (200, 200),
    "years": (70, 400),
    "survival": (100, 100),
    "stress": (5, 85),
    "alive": (5, 85),
    "walk": (200, 200),
    "command": (20, 70),
    "chance": (100, 10),
    "market": (1600, 600),
    "crash": (40, 20),
}


def test_each_rung_is_counted_alone_and_one_row_a_rung_is_kept(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Span and crash asked for real, the others made to refuse everything: twelve rows, each of
    every planted market; a rung passing everything shows it; a deep count cut off keeps them."""
    monkeypatch.setenv("KESTREL2_DATA", str(tmp_path))
    path = tmp_path / "judge" / "rung_rates.jsonl"
    whole, real = jb.BOARD_RUNGS, judge.lived
    span = next(r for r in whole if r.name == "span")
    markets = list((span.asked or judge.PLANTED).values())

    def lived(plant: Any, seed: int) -> Any:
        return real(plant, seed) if any(plant is p for p in markets) else None

    def always(said: bool) -> Callable[[Any, dict[str, float]], bool]:
        return lambda _world, _marks: said

    def rows() -> dict[str, dict[str, Any]]:
        kept = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        assert [row["rung"] for row in kept] == [r.name for r in whole], "one row a rung"
        assert {row["ladder"] for row in kept} == {judge_counted.mark()}
        return {row["rung"]: row for row in kept}

    stubs = tuple(
        r if r.name in ("span", "crash") else r._replace(judge=always(False)) for r in whole
    )
    monkeypatch.setattr(judge, "lived", lived)
    monkeypatch.setattr(jb, "BOARD_RUNGS", stubs)
    judge_rates.main(["rungs"])
    got = rows()
    assert set(got) == set(PLANTED_OF)
    for rung, (no, yes) in PLANTED_OF.items():
        passed = yes if rung in ("span", "crash") else 0
        assert (got[rung]["refuse"], got[rung]["pass"]) == ([no, no], [passed, yes]), rung

    loose = tuple(r._replace(judge=always(True)) if r.name == "span" else r for r in stubs)
    monkeypatch.setattr(jb, "BOARD_RUNGS", loose)
    judge_rates.main(["rungs"])
    assert (rows()["span"]["refuse"], rows()["span"]["pass"]) == ([0, 20], [5, 5])

    def cut_off(*_: object, **__: object) -> None:
        raise SystemExit("cut off")

    path.unlink()
    monkeypatch.setattr(judge_rates, "counted", cut_off)
    with pytest.raises(SystemExit, match="cut off"):
        judge_rates.main([])
    assert set(rows()) == set(PLANTED_OF)
