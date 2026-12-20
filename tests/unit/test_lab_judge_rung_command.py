"""The command rung: the markets with a line the command's two questions refuse are its own."""

from lab import judge, judge_rung


def test_a_market_in_pence_young_missing_or_adjusted_is_refused_by_the_command_rung_alone() -> None:
    """The command rung, in a file of its own, owns the markets with a line in pence, too young,
    missing or offered on adjusted prices, refuses each on every seed, is asked of every planted
    market, and passes the rest, a holed, short or late line among them, at its frozen rates."""
    placed = {p.rung.name: p for p in judge_rung.discover()}
    assert "command" in placed, "no command rung in a place of its own"
    command = placed["command"]
    own = ("pence", "young", "missing", "adjusted")
    assert command.owns == {w: "command" for w in own} and command.rung.asked is None
    assert command.rung in judge.WRITTEN
    answers = judge.DOOR_COLUMNS["command"][1]
    tally = judge.board((command.rung,), seeds=5)["command"]
    for world in own:
        assert tally[world] == (5, 5), (world, tally[world])
    for world, (right, tried) in tally.items():
        assert right >= int(answers[world].rate * tried), (world, right, answers[world])
