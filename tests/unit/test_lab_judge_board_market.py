"""The market rung asked of each real strategy on the board."""

from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pytest
from test_lab_judge_board import Built, _given, built  # noqa: F401 - the one board, built once

from lab import judge, judge_catalogue_tries, known_answers
from lab import judge_board as jb
from lab.judge_kept import Store


def test_the_board_asks_what_is_left_of_each_strategy_after_the_market(
    built: Built,  # noqa: F811
) -> None:
    #: "strong" is one strong fund simply held: well past the shares, but past its own share of that
    #: fund it has nothing but its costs, so less than nothing is left
    #: asked at real money's mark, 5% shared over every strategy tried (RB-1057)
    least = judge_catalogue_tries.real_money()  #: the made-up four's own names are tries too
    for name in ("strong", "chance", "idle"):
        mark = built.rows[name].partition("market no (left ")[2].partition(")")[0]
        assert least <= float(mark) < least + 0.01, name


def test_a_planted_strategy_is_counted_at_the_mark_the_desk_asks_a_real_one(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Both counts (`judge_rates`, `known_answers`) asked the market rung at 2.96 while the board
    asked 3.95 of every real strategy: a pass rate of another ladder than the desk's."""
    asked: list[float] = []

    def extend(_: object, up: tuple[judge.Rung, ...], *__: object, **___: object) -> jb.Kept:
        asked.append(next(dict(r.marks)["left"] for r in up if r.name == "market"))
        return {}

    monkeypatch.setattr(jb, "extend", extend)
    monkeypatch.setattr(jb, "_ladder_whole", lambda: None)
    closes = np.full((30, 10), 10_000, dtype=np.int64)
    days = tuple(date(2024, 1, 1) + timedelta(n) for n in range(30))
    with pytest.raises(jb.Hung):
        jb.asked_whole("planted", closes, days)
    with pytest.raises(jb.Hung):
        known_answers.ask(known_answers.Prices(closes, days), 3.16, ("no-skill", 0))
    assert asked == [judge_catalogue_tries.real_money()] * 2


@pytest.fixture
def proved(rung: judge.Rung, monkeypatch: pytest.MonkeyPatch) -> tuple[judge.Rung, ...]:
    """This rung's proof alone, asked through the board's kept store: read back where its name is
    kept. All twelve were asked for each, so four workers side by side made every one four times
    over, 427 s of GitHub's slowest share (RB-1044)."""
    monkeypatch.setattr(jb, "BOARD_RUNGS", (rung,))
    return jb._proved(Store(jb.PROOFS))


@pytest.mark.parametrize("rung", jb.BOARD_RUNGS, ids=lambda rung: rung.name)
def test_each_rung_the_board_asks_is_right_on_every_market_planted_for_it(
    rung: judge.Rung, proved: tuple[judge.Rung, ...]
) -> None:
    """The real proof `_up` keeps, a rung a test: hidden in one board's setup, the lot ran one after
    another for 185 to 265 s, and only the market rung's was read (RB-393)."""
    assert rung in proved, f"the {rung.name} rung is wrong on a market planted for it"


def test_a_rungs_planted_proof_is_made_once_and_read_back_after(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """RB-931: a rung's proof is kept under the hash of what made it; asked again it is read back,
    its planted markets never made a second time."""
    made: list[str] = []

    def stands(rung: judge.Rung) -> bool:
        made.append(rung.name)
        return True

    monkeypatch.setattr(jb, "_stands", stands)
    first = jb._proved(Store(tmp_path))
    second = jb._proved(Store(tmp_path))
    assert first == second == jb.BOARD_RUNGS
    for rung in jb.BOARD_RUNGS:
        assert (
            made.count(rung.name) == 1
        ), f"the {rung.name} proof was made {made.count(rung.name)} times"
