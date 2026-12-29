"""A rung's planted proof, as the board keeps it: read, never made again for the same code."""

import pytest

from lab import judge, judge_board
from lab.judge_kept import Store


def proof_stands(rung: judge.Rung) -> bool:
    """Whether every planted market of the rung's own column is answered at its frozen rate, over
    every seed (`judge.faults` finds nothing): the board's own proof of this one rung, named by
    every file its making can read (RB-1044), so changed code is proved anew."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(judge_board, "BOARD_RUNGS", (rung,))
        return judge_board._proved(Store(judge_board.PROOFS)) == (rung,)
