"""Each researched strategy page in exactly one state, counted to the total."""

import re
from datetime import date
from pathlib import Path

import pytest

from lab import judge_counted, judge_results, researched_states
from lab.judge_final import Verdict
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


def test_the_command_counts_a_planted_list_and_ends_red_while_a_page_is_in_no_state(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Six planted pages, one refused by luck in the kept answers: each state counted, the unsure
    page named, the total beside the list's own, the freeing block named; red until none is left."""
    data = tmp_path / "data"
    data.mkdir()
    rungs: dict[str, list[object]] = {"costs": [True, None, None], "luck": [False, 2.0, 3.87]}
    judge_results.keep(
        data, "zz-refused", Verdict.REFUSED.value, rungs, date(2026, 12, 26), judge_counted.mark()
    )
    rows = [
        ("zz-data", "DATA", "vix-futures"),
        ("zz-pair-a", "ONE BLOCK", "pair-spread"),
        ("zz-pair-b", "ONE BLOCK", "pair-spread"),
        ("zz-refused", "RUNS TODAY", ""),
        ("zz-runs", "RUNS TODAY", ""),
        ("zz-unsure", "UNSURE", ""),
    ]
    listing = tmp_path / "researched.tsv"

    def write(kept: list[tuple[str, str, str]]) -> None:
        lines = ["id\tclass\twhat it needs", *("\t".join(row) for row in kept)]
        listing.write_text("\n".join(lines) + "\n", encoding="utf-8")

    write(rows)
    before = sorted(p.name for p in tmp_path.rglob("*"))
    assert researched_states.main([str(listing)], data) == 1
    said = capsys.readouterr().out
    for state, count in [
        ("needs data", 1),
        ("needs one block", 2),
        ("refused at a rung", 1),
        ("runs today", 1),
    ]:
        assert re.search(rf"{state}\D+{count}\b", said), said
    assert "zz-unsure" in said and "pair-spread" in said, said
    assert re.search(r"\b6 of 6\b", said), said
    assert sorted(p.name for p in tmp_path.rglob("*")) == before, "the command wrote a file"
    write(rows[:-1])
    assert researched_states.main([str(listing)], data) == 0
    listing.write_text("id\tclass\nzz-data\tDATA\n", encoding="utf-8")
    with pytest.raises(ValueError, match="what it needs"):
        researched_states.main([str(listing)], data)
    write([*rows[:-1], rows[0]])
    with pytest.raises(ValueError, match="zz-data"):
        researched_states.main([str(listing)], data)


def test_a_page_with_one_row_a_fund_is_counted_as_built(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """g2444 has a row for UUP and one for FXE; g244 has none of its own."""
    for name in ("g2444-UUP", "g2444-FXE"):
        (tmp_path / f"{name}.toml").write_text("", encoding="utf-8")
    monkeypatch.setattr(researched_states, "CARD_FOLDER", tmp_path)

    def state(page: str, frozen: set[str], kept: dict[str, dict[str, object]]) -> State:
        row = {"id": page, "class": "ONE BLOCK", "what it needs": "a part"}
        return sort_pages([researched_states._page(row, frozen, kept)]).states[page]

    refused: dict[str, dict[str, object]] = {
        "g2444-UUP": {"verdict": Verdict.REFUSED.value, "rungs": {"luck": [False]}}
    }
    assert state("g2444", set(), {}) is State.ROW_ON_MAIN
    assert state("g2444", {"g2444-FXE"}, {}) is State.FROZEN
    assert state("g2444", {"g2444-FXE"}, refused) is State.REFUSED
    assert state("g244", {"g2444-FXE"}, refused) is State.NEEDS_BLOCK
