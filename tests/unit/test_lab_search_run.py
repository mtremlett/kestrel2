"""The one run of the frozen strategy list: the nine in order, every row kept, never twice."""

from datetime import date
from pathlib import Path

import pytest

from lab import judge_board, judge_counted, search_door, search_run

NINE = (
    "permanent trend",
    "winter",
    "mix control",
    "risk trend",
    "dual bonds",
    "trend speeds",
    "canary",
    "bonds agree",
    "chosen mix",
)  #: F1 to F9, the list's own order


def _freeze(file: Path, names: tuple[str, ...]) -> None:
    """Write the door's freeze file for `names`, each under its present code."""
    marks = "".join(f'"{name}" = "{search_door.code_mark(name)}"\n' for name in names)
    file.write_text("[code]\n" + marks, encoding="utf-8")


def test_the_one_run_asks_the_nine_in_their_order_keeps_every_row_and_is_refused_unready_or_twice(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Refused, nothing asked and nothing kept, while a rule is not frozen or the ladder is not
    proven; a refusal for the prices spends nothing; then the nine are asked once each in the
    list's order, a rule that faults leaves its row and the rest go on, and a second run is
    refused with every row as it was."""
    assert search_run.ORDER == NINE and sorted(NINE) == sorted(search_door.names())
    asked: list[str] = []
    data, frozen = tmp_path / "data", tmp_path / "search_registered.toml"
    proven = judge_counted.Standing("c" * 64)
    unproven = judge_counted.Standing("c" * 64, "not counted since a rung last changed")
    monkeypatch.setattr(search_door, "FROZEN_CODE", frozen)
    monkeypatch.setattr(judge_counted, "standing", lambda _: proven)

    def ask(name: str) -> tuple[str, ...]:
        asked.append(name)
        if name == "winter":
            raise ValueError("a planted fault")
        return (f"{name}; luck 1.00", "its second line")

    def shut(name: str) -> tuple[str, ...]:
        raise judge_board.Refused(f"not held: VTI, asked for {name}")

    with pytest.raises(judge_board.Refused, match="permanent trend.*not frozen"):
        search_run.run(ask, data)
    _freeze(frozen, NINE[:-1])
    with pytest.raises(judge_board.Refused, match="chosen mix.*not frozen"):
        search_run.run(ask, data)
    _freeze(frozen, NINE)
    monkeypatch.setattr(judge_counted, "standing", lambda _: unproven)
    with pytest.raises(judge_board.Refused, match="not counted since a rung last changed"):
        search_run.run(ask, data)
    monkeypatch.setattr(judge_counted, "standing", lambda _: proven)
    with pytest.raises(judge_board.Refused, match="not held: VTI"):
        search_run.run(shut, data)
    assert not asked and search_run.kept(data) == (), "nothing asked, nothing spent"
    search_run.run(ask, data)
    rows = search_run.kept(data)
    assert asked == list(NINE) and tuple(row.rule for row in rows) == NINE
    for row in rows:
        if row.rule == "winter":
            assert row.said == () and "a planted fault" in row.fault
        else:
            assert row.said == (f"{row.rule}; luck 1.00", "its second line") and row.fault == ""
    with pytest.raises(judge_board.Refused, match="already"):
        search_run.run(ask, data)
    assert asked == list(NINE) and search_run.kept(data) == rows


def test_the_runs_command_asks_the_board_itself_for_each_of_the_nine_and_keeps_each_answer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The run's own command hands each rule's name to the board's one command (reached as
    `judge_board.command`), in the list's order, with the day judged and the data folder its
    answers are kept in, where the A-GATE reads a pass; what the board said is each rule's row,
    and a second command is refused with nothing asked again."""
    asked: list[tuple[date, str, Path]] = []
    data, frozen = tmp_path / "data", tmp_path / "search_registered.toml"
    _freeze(frozen, NINE)
    monkeypatch.setattr(search_door, "FROZEN_CODE", frozen)
    monkeypatch.setattr(judge_counted, "standing", lambda _: judge_counted.Standing("c" * 64))

    def board(_door: object, judged: date, **told: object) -> tuple[str, ...]:
        asked.append((judged, str(told["only"]), Path(str(told["keep"]))))
        return (f"{told['only']}; final: REFUSED",)

    monkeypatch.setattr(judge_board, "command", board)
    rows = search_run.main(data, date(2026, 12, 22))
    assert asked == [(date(2026, 12, 22), name, data) for name in NINE]
    assert rows == search_run.kept(data)
    assert [row.said for row in rows] == [(f"{name}; final: REFUSED",) for name in NINE]
    with pytest.raises(judge_board.Refused, match="already"):
        search_run.main(data, date(2026, 12, 23))
    assert len(asked) == len(NINE)
