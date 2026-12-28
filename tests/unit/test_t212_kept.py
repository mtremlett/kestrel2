"""t212_kept: a kept holding never reaches the public repository."""


def test_a_made_up_holding_in_a_changed_line_is_found() -> None:
    """A made-up fund code and share count in changed lines are named; a clean line is not."""
    from desk import t212_kept

    kept = {"GB00ZZ9999991": 137}
    lines = ["buy GB00ZZ9999991 at 101.5", "hold 137 shares", "a plain line", "1370 shares"]
    assert t212_kept.public_leaks(lines, kept) == [lines[0], lines[1]]
    assert t212_kept.public_leaks(lines, {}) == []
