"""card_same: a change of when a row trades, at what price or on what sum is told as moved."""

from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import pytest
from test_lab_card_board import ROW, Store

from desk.lines import TAG
from lab import card_board, card_freeze, card_rows, card_same

ROWS = {  #: each row's fund, fill and sum; only g2 is ever changed
    "g1": ("GLD", "same_close", ""),
    "g2": ("GLD", "same_close", ""),
    "g3": ("GLD", "next_open", ""),
}
Feed = Callable[[card_board.Fed], card_board.Fed]
AT = 700  #: the one session whose price a change of code moves


def _dearer(fed: card_board.Fed) -> card_board.Fed:
    """One session's prices a penny higher, as a change to how a price is turned would do."""
    closes = fed.closes.copy()
    closes[AT] += 1
    return replace(fed, closes=closes)


def _unchanged(fed: card_board.Fed) -> card_board.Fed:
    """The board's code as it is: a row read as it is read now."""
    return fed


def _later(fed: card_board.Fed) -> card_board.Fed:
    """Five more sessions needed before the row can decide."""
    return replace(fed, warm=fed.warm + 5)


def _moved_alone(code: int, words: dict[str, str]) -> bool:
    """Whether a change was compared, told as moved from a session and a new try for g2 alone."""
    moved = words.get("g2", "")
    alone = words.get("g1") == words.get("g3") == "the same"
    return code == 0 and alone and moved.startswith("moved from ") and "a new try" in moved


def test_lab_card_same_price_and_time_a_row_is_told_as_moved_alone_and_other_bars_are_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    (rows := tmp_path / "rows").mkdir()
    monkeypatch.setattr(card_rows, "CARDS", rows)
    monkeypatch.setattr(card_freeze, "CARDS", rows)
    monkeypatch.setattr(card_freeze, "FROZEN_ROWS", tmp_path / "frozen.toml")
    card_freeze.FROZEN_ROWS.write_text('[rows]\ng1 = "m"\ng2 = "m"\ng3 = "m"\n', "utf-8")
    store, read = Store(), card_board.read
    store.held |= {"TLT" + tail: store.held["GLD" + tail] for tail in ("", TAG)}  #: read by no row
    days: list[str] = []

    def keep(name: str, g2: tuple[str, str, str] = ROWS["g2"], code: Feed = _unchanged) -> Path:
        """The three rows kept, g2 as its file is given and as the board's changed code reads it."""
        for row, (fund, fill, more) in (ROWS | {"g2": g2}).items():
            text = ROW.format(fund=fund, fill=fill, more=f'signal = "SPY"\n{more}')
            (rows / f"{row}.toml").write_text(text, "utf-8")

        def changed(row: str, door: card_board.Door) -> card_board.Fed:
            fed = read(row, door)
            days[:] = map(str, fed.days)
            return code(fed) if row == "g2" else fed

        monkeypatch.setattr(card_board, "read", changed)
        assert card_same.main(["keep", str(tmp_path / name)], store) == 0
        return tmp_path / name

    def told(one: Path, other: Path) -> tuple[int, str, dict[str, str]]:
        capsys.readouterr()
        code = card_same.main(["compare", str(one), str(other)])
        said = capsys.readouterr().out
        return code, said, dict(x.split(": ", 1) for x in said.splitlines() if ": " in x)

    first = keep("before.txt")
    code, _, words = told(first, keep("again.txt"))
    assert (code, words) == (0, dict.fromkeys(ROWS, "the same")), "nothing changed"

    wrong = []
    for what, after in {
        "traded at the next open": keep("open.txt", ("GLD", "next_open", "")),
        "the same sum each trade": keep("sum.txt", ("GLD", "same_close", 'sum = "fixed"')),
        "a fund no other row reads": keep("fund.txt", ("TLT", "same_close", "")),
        "more sessions to warm up": keep("warm.txt", code=_later),
        "one session's price": keep("price.txt", code=_dearer),
    }.items():
        code, said, words = told(first, after)
        if not _moved_alone(code, words):
            wrong.append(f"{what}: {said.strip()}")
    assert not wrong, "\n".join(wrong)
    assert told(first, tmp_path / "price.txt")[2]["g2"].startswith(f"moved from {days[AT]}")

    # A bar both records read, and that differs, still refuses them, a swap of fund or not.
    gold = store.held["GLD" + TAG] = list(store.held["GLD" + TAG])
    gold[40] = replace(gold[40], volume=gold[40].volume + 1)
    for name, g2 in (("bars.txt", ROWS["g2"]), ("both.txt", ("TLT", "same_close", ""))):
        code, said, _ = told(first, keep(name, g2))
        assert code == 1 and "bars differ" in said, said
