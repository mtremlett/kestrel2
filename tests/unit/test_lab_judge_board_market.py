"""The market rung asked of each real strategy on the board."""

from pathlib import Path

import pytest
from test_lab_judge_board import Built, _given, built  # noqa: F401 - the one board, built once

from lab import judge, judge_catalogue_tries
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
