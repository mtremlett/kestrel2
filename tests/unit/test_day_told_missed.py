"""The weekly line names the signals the desk did not take and would have won on (MSG-13)."""

from datetime import date
from decimal import Decimal
from pathlib import Path

from desk import book, day_told, halt
from desk.lines import Line
from desk.store import Bar

CLOSES = {"AAA": 110, "BBB": 120, "CCC": 130, "DDD": 140, "EEE": 150, "FFF": 103, "GGG": 80}


def _bar(day: date, close: int) -> Bar:
    c = Decimal(close)
    return Bar(day, c, c, c, c, 10**7)


def test_the_weekly_line_names_the_five_best_missed_winners_and_what_stopped_each(
    tmp_path: Path,
) -> None:
    before, on, since = date(2025, 1, 31), date(2025, 2, 3), date(2025, 2, 7)
    archive, listed = dict[Line, tuple[Bar, ...]](), list[halt.Blocked]()
    for symbol, close in CLOSES.items():
        name = f"20250131-rsi2-{symbol}"
        archive[Line(symbol, "LSE", "GBP", 1)] = _bar(before, 100), _bar(since, close)
        made = book.intend(tmp_path, name, ("rsi2", symbol, on), _bar(before, 100))
        book.chain(tmp_path, made, book.Sent(name, 0, "too big", halt.Blocker.GATE, 5))
        listed.append(halt.Blocked(name, halt.Blocker.GATE, 0, f"{name}: too big"))
    halt.note(tmp_path, on, listed)
    told: list[str] = []
    day_told._blocked_week(tmp_path, archive, date(2025, 2, 10), lambda _n, w: told.append(w))
    words = " ".join(told)
    assert "GATE 7" in words, words
    places = [words.find(symbol) for symbol in ("EEE", "DDD", "CCC", "BBB", "AAA")]
    assert -1 not in places and places == sorted(places), f"not named, largest first: {words}"
    assert "EEE rsi2 +50.0% (GATE)" in words and "AAA rsi2 +10.0% (GATE)" in words, words
    assert "1 more" in words and "FFF" not in words and "GGG" not in words, words
    bare, again = tmp_path / "bare", list[str]()
    bare.mkdir()
    made = book.intend(bare, "z", ("rsi2", "AAA", on), _bar(before, 100))
    book.chain(bare, made, book.Sent("z", 0, "halted", halt.Blocker.HALT))
    day_told._blocked_week(bare, archive, date(2025, 2, 10), lambda _n, w: again.append(w))
    assert "AAA rsi2 +10.0% (HALT)" in " ".join(again), "a winner with no morning count is lost"
