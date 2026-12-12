"""The ladder's verdict on the fixture book, pinned (EASED on, since ease-switch-on)."""

from __future__ import annotations

from pathlib import Path

import pytest
from test_lab_ladder import (  # noqa: F401 - the calibrated fixtures are used by name
    EDGE,
    ISF,
    NOISE,
    VUSA,
    _door,
    _rows,
    _set,
    calibrated_costs,
    calibrated_pot,
)

from desk import orders
from lab import ladder, ladder_table
from lab.cell import Cell

#: its worlds' figures were calibrated and pinned on POT and CALIBRATED_COSTS, so it sizes and
#: costs on those, whatever the desk's; the schedule it names is the desk's own
pytestmark = pytest.mark.usefixtures("calibrated_pot", "calibrated_costs")
COST = f"after every cost ({orders.BROKER})"
GOLDEN = [
    (
        "THIN",
        {
            "ci": (
                "PASS",
                "the mean gain beyond the bills lies in 0.0742 to 0.1703 after costs; "
                "needs above nothing",
            ),
            "costs": ("PASS", "the edge holds to 25.6 times the costs; needs 2"),
            "cpcv": (
                "PASS",
                "58 trades in 6 stretches, 3 purged at the cuts; of 15 splits with 2 held out, "
                "chosen in-sample in 15, lost out-of-sample in 0 of those, a stretch "
                "consistency of 1.00; chosen in all and lost in none asked",
            ),
            "deflated": ("PASS", "a deflated Sharpe of 1.00; 0.9 passes and under 0.5 fails"),
            "fit": (
                "FAIL",
                "FAIL: moves 0.91 with supertrend_10_3 on paper; WEAK above 0.7, FAIL above 0.9",
            ),
            "first": (
                "PASS",
                f"61 trades judged, their mean gain {COST} 5.09 standard errors above "
                "nothing; 30 trades and 2 asked",
            ),
            "folds": (
                "WEAK",
                "the worst of 5 yearly folds, 2022: 7 trades pooled over 2 lines, their mean day "
                "-0.48 standard errors from nothing; on the history before it, 8.71",
            ),
            "late": (
                "PASS",
                "a bar late, 61 trades, mean gain 11.41% after costs, 4.70 standard errors; on "
                "time, 61 trades, mean gain 12.62% after costs, 5.09 standard errors; 2 standard "
                "errors asked on 30 or more trades",
            ),
            "liquidity": (
                "PASS",
                "its worst leg took 0.0213% of VUSA's volume on 2016-02-11, needs at most 1%; "
                "capacity about 469,484 pounds",
            ),
            "luck": (
                "PASS",
                "its chance of 1.8e-06, times 2 trials of the breakout_20_10 family, is 3.6e-06; "
                "0.05 or under asked",
            ),
            "market": (
                "PASS",
                "over 6160 days, 13.13 standard errors beyond -0.01 of ISF's moves and 15.68 "
                "beyond 0.42 of its own line's; 2 asked of both",
            ),
            "regime": ("WEAK", "up days THIN on 20 trades, down days PASS on 39; both must pass"),
            "regimes": (
                "PASS",
                "first window PASS, second PASS, cut at 2018-06-08; both must pass",
            ),
            "shuffle": (
                "PASS",
                "100 shuffles of its days, its share among them 0.010; 0.05 or under passes",
            ),
            "stress": (
                "PASS",
                "worst: a black swan's night, waking 2020-07-29 lost 208.40 pounds; the limit is "
                "400.00; untested: the 2008 crash",
            ),
            "yearly": ("PASS", "a yearly Sharpe of 1.24; over 2.0 is doubted"),
            "plateau": (
                "PASS",
                "NOT APPLICABLE: breakout_20_10 carries no settings to choose among, so none was "
                "picked from a peak (decision a)",
            ),
            "reproduce": (
                "PASS",
                "no author's figure: judged on determinism: run again on the same bars and code, "
                "it gave the identical verdict, 61 trades at 5.09 standard errors",
            ),
        },
    ),
    (
        "FAIL",
        {
            "first": (
                "FAIL",
                f"97 trades judged, their mean gain {COST} -0.03 standard errors above "
                "nothing; 30 trades and 2 asked",
            ),
        },
    ),
]


#: rung 12, the basket (L18, easing 2): the fixture book's one rule, its two lines pooled
#: B5, 12 Dec (his "five checks"): the answer is the five alone, so the folds' WEAK and the rest are
#: information and it is a PASS, where the old scorecard said INCUBATE; luck and years are read on
#: the marked days, and survival is the lesser of the stress and the Monte Carlo (five places).
BASKET = (
    "PASS",
    {
        "first": (
            "PASS",
            f"158 trades judged, their mean gain {COST} 4.48 standard errors above nothing; "
            "30 trades and 2 asked",
        ),
        "luck": ("PASS", "6134 marked days, 3.16 standard errors asked of the 1 rules tried"),
        "years": (
            "PASS",
            "the last 5 whole years together above nothing, none 2.0 standard errors below",
        ),
        "montecarlo": (
            "PASS",
            "worst fall 8.0% (95th of 1000 10-year paths), books of 5 places, limit 15%",
        ),
        "survival": (
            "PASS",
            "the lesser of the stress, worst: a black swan's night, waking 2020-07-29 lost "
            "207.97 pounds; the limit is 400.00; untested: the 2008 crash, and the Monte Carlo, "
            "worst fall 8.0% (95th of 1000 10-year paths), books of 5 places, limit 15%",
        ),
        "deflated": ("PASS", "a deflated Sharpe of 1.00; 0.9 passes and under 0.5 fails"),
        "yearly": ("PASS", "a yearly Sharpe of 1.09; over 2.0 is doubted"),
        "folds": (
            "WEAK",
            "the worst of 5 yearly folds, 2022: 7 trades pooled over 2 lines, their mean day "
            "-0.48 standard errors from nothing; on the history before it, 8.71",
        ),
        "stress": (
            "PASS",
            "worst: a black swan's night, waking 2020-07-29 lost 207.97 pounds; "
            "the limit is 400.00; untested: the 2008 crash",
        ),
        "costs": ("PASS", "the edge holds to 10.8 times the costs; needs 2"),
        "cpcv": (
            "PASS",
            "148 trades in 6 stretches, 10 purged at the cuts; of 15 splits with 2 held out, "
            "chosen in-sample in 15, lost out-of-sample in 0 of those, a stretch "
            "consistency of 1.00; chosen in all and lost in none asked",
        ),
        "retail": (
            "PASS",
            "basket 117.7% return, 2.5% worst fall, Sharpe 0.116; market 31.1%, 33.2%, 0.009; "
            "its Sharpe, or 80% of its return with 60% of its fall, asked",
        ),
        "market": (
            "PASS",
            "over 6134 days, 9.21 standard errors beyond 0.03 of ISF's moves and 9.37 beyond "
            "0.06 of its own lines held equally; 2 asked of both",
        ),
    },
)


def test_the_basket_answer_on_the_fixture_book_is_pinned() -> None:
    """O95 I6 (pattern 14's debt, B5): every rung's verdict on the fixture is pinned, the
    basket's (rung 12) beside the cells' above, so a drift in its judgement shows here."""
    todo = [Cell("breakout_20_10", line, ladder.START, ladder.END) for line in (VUSA, ISF)]
    door = _door({VUSA: EDGE, ISF: NOISE})
    (row,) = ladder_table.baskets(door, {}, todo, [todo[0].strategy], ladder.FIRST)
    assert (row["answer"], {k: tuple(v) for k, v in row["rungs"].items()}) == BASKET


def test_the_ladder_answers_on_the_fixture_book_are_pinned(tmp_path: Path) -> None:
    ladder.run(tmp_path, _door({VUSA: EDGE, ISF: NOISE}), {}, _set(VUSA, ISF))
    got = [
        (row["answer"], {k: tuple(v) for k, v in row["rungs"].items()}) for row in _rows(tmp_path)
    ]
    assert got == GOLDEN


def test_one_line_through_the_eased_ladder_end_to_end_is_graded_on_every_rung(
    tmp_path: Path,
) -> None:
    """A tiny fixture (one cell, its market beside), EASED on: the row is graded, not unrun."""
    ladder.run(tmp_path, _door({VUSA: EDGE, ISF: NOISE}), {}, _set(VUSA))
    (row,) = _rows(tmp_path)
    assert {"first", "folds", "market", "stress"} <= set(row["rungs"])
