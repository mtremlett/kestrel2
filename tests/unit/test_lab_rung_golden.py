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
            "ci": (
                "DOUBT",
                "the mean gain beyond the bills lies in -0.0093 to 0.0091 after costs; "
                "needs above nothing",
            ),
            "costs": ("FAIL", "the edge holds to 1.2 times the costs; needs 2"),
            "cpcv": (
                "FAIL",
                "92 trades in 6 stretches, 5 purged at the cuts; of 15 splits with 2 held out, "
                "chosen in-sample in 9, lost out-of-sample in 6 of those, a stretch "
                "consistency of 0.33; chosen in all and lost in none asked",
            ),
            "fit": ("FAIL", "the first rung did not pass it, so no running rule is set beside it"),
            "first": (
                "FAIL",
                f"97 trades judged, their mean gain {COST} -0.03 standard errors above "
                "nothing; 30 trades and 2 asked",
            ),
            "late": ("FAIL", "the first rung did not pass it, so nothing is priced a bar late"),
            "liquidity": ("FAIL", "the first rung did not pass it, so its volume is not read"),
            "regimes": (
                "FAIL",
                "first window FAIL, second DOUBT, cut at 2018-06-08; both must pass",
            ),
        },
    ),
]


#: rung 12, the basket (L18, easing 2): the fixture book's one rule, its two lines pooled
BASKET = (
    "INCUBATE",
    {
        "first": (
            "PASS",
            f"158 trades judged, their mean gain {COST} 4.48 standard errors above nothing; "
            "30 trades and 2 asked",
        ),
        "luck": ("PASS", "its chance of 7.1e-06, times 1 trials, is 7.1e-06; 0.05 or under asked"),
        "deflated": ("PASS", "a deflated Sharpe of 1.00; 0.9 passes and under 0.5 fails"),
        "yearly": ("PASS", "a yearly Sharpe of 1.09; over 2.0 is doubted"),
        "folds": (
            "WEAK",
            "the worst of 5 yearly folds, 2022: 7 trades pooled over 2 lines, their mean day "
            "-0.48 standard errors from nothing; on the history before it, 8.71",
        ),
        "stress": ("PASS", "the least of its lines' stress"),
        "costs": ("PASS", "the edge holds to 10.8 times the costs; needs 2"),
        "cpcv": (
            "PASS",
            "148 trades in 6 stretches, 10 purged at the cuts; of 15 splits with 2 held out, "
            "chosen in-sample in 15, lost out-of-sample in 0 of those, a stretch "
            "consistency of 1.00; chosen in all and lost in none asked",
        ),
        "retail": (
            "PASS",
            "basket 348.4% return, 4.4% worst fall, Sharpe 0.055; market 32.8%, 33.2%, 0.010; "
            "its Sharpe, or 80% of its return with 60% of its fall, asked",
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
