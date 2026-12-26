"""Each researched strategy page in exactly one state, counted to the total."""

import pytest

from lab.researched_states import Page, State, next_block, sort_pages


def test_each_researched_page_has_one_state_the_states_add_to_the_total_and_the_most_freeing_block_is_named(  # noqa: E501 - the box's named check
) -> None:
    """Nine planted pages: one state each, the unsure one named, the counts add up."""
    pages = [
        Page("g1", sort="RUNS TODAY"),
        Page("g2", sort="ONE BLOCK", needs="volatility-weights"),
        Page("g3", sort="ONE BLOCK", needs="volatility-weights"),
        Page("g4", sort="ONE BLOCK", needs="pair-spread"),
        Page("g5", sort="DATA", needs="vix-futures"),
        Page("g6", sort="RUNS TODAY", row="g6_row"),
        Page("g7", sort="RUNS TODAY", row="g7_row", frozen=True),
        Page("g8", sort="RUNS TODAY", row="g8_row", frozen=True, refused_at="luck"),
        Page("g9", sort="UNSURE"),
    ]
    tally = sort_pages(pages)
    assert tally.states["g1"] is State.RUNS_TODAY
    assert tally.states["g2"] is State.NEEDS_BLOCK
    assert tally.states["g5"] is State.NEEDS_DATA
    assert tally.states["g6"] is State.ROW_ON_MAIN
    assert tally.states["g7"] is State.FROZEN
    assert tally.states["g8"] is State.REFUSED
    assert tally.stateless == ("g9",)
    assert sum(tally.counts.values()) + len(tally.stateless) == len(pages)
    assert tally.counts[State.NEEDS_BLOCK] == 3
    assert next_block(pages) == "volatility-weights"
    with pytest.raises(ValueError, match="g1"):
        sort_pages([*pages, Page("g1", sort="RUNS TODAY")])
    assert next_block([pages[0], pages[8]]) is None
    assert sort_pages([Page("t", ticket="T1", judged=True)]).states["t"] is State.TICKET
    assert sort_pages([Page("b", sort="ONE BLOCK")]).stateless == ("b",)
