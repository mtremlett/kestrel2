"""RB-1171: the four funds the Kaufman sheets read are polled live, watched and never traded."""

from desk import keeper, lines


def test_the_four_funds_the_kaufman_sheets_read_are_polled_and_never_traded() -> None:
    four = {"DIA", "GLD", "HYG", "JNK"}
    mine = {ln.symbol: ln for ln in lines.POLLED_LINES if ln.venue == "US" and ln.symbol in four}
    assert mine.keys() == four, f"no live prices are asked for {sorted(four - mine.keys())}"
    for name, line in mine.items():
        assert (line.currency, line.leverage) == ("USD", 1)
        assert line.isin and line.isin.startswith("US") and lines.valid_isin(line.isin), name
        assert line.source and "page" in line.source, f"{name}: no page is named for its facts"
    assert mine["GLD"].real_moves == lines.moves_of("GLD"), "its true big day stays on record"
    assert not four & {ln.symbol for ln in (*lines.LINES, *lines.TRADED)}, "watched, never traded"
    assert keeper.POLLED[5][0] == len(lines.POLLED_LINES)
