"""The board names a landed rung it does not ask."""

import pytest

from lab import judge_board


def test_a_rung_that_has_landed_and_is_not_asked_turns_the_board_red_by_its_name() -> None:
    """A landed rung left out is named; a rung not built is not a fault."""
    with pytest.raises(ValueError, match="years"):
        judge_board.refuse_unasked(["luck", "years"], ["luck"])
    judge_board.refuse_unasked(["luck"], ["luck", "mark"])
    assert judge_board.unasked(["luck", "years"], ["luck"]) == ("years",)
