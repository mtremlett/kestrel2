"""A geared pound fund's day is judged beside its index's own move times its gearing (RB-1108)."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from desk import bars
from desk.lines import POLLED_LINES, POUND, Line
from desk.store import Bar
from lab import universe

BY = {(line.venue, line.symbol): line for line in POLLED_LINES}
GOLD3, GOLD = BY["LSE", "3LGO"], BY["LSE", "SGLN"]
TECH5, TECH = BY["LSE", "5QQQ"], BY["LSE", "EQQQ"]
CHIP2, CHIP = BY["LSE", "2MU"], BY["US", "MU"]
DAYS = [date(2026, 12, 7) + timedelta(n) for n in range(5)]  #: Monday to Friday, all open


def _days(*closes: str, days: list[date] = DAYS) -> list[Bar]:
    return [Bar(day, *(Decimal(c),) * 4, 1000) for day, c in zip(days, closes, strict=True)]


def _store(home: Path, index: Line | None, *moves: str) -> Path:
    """A store holding the pound at 1.28 and, if any, the index's closes."""
    path = home / bars.LIVE
    path.parent.mkdir(parents=True, exist_ok=True)
    with bars.writing(path, bars.Source.IBKR) as held:
        held.days(POUND, _days(*("1.28",) * 5))
        if index is not None:
            held.days(index, _days(*moves))
    return path


def _entered(
    path: Path, line: Line, given: list[Bar], source: bars.Source = bars.Source.ARCHIVE
) -> tuple[list[int], list[str]]:
    """Which of the week's days a round leaves held, and what it named."""
    with bars.writing(path, source) as held:
        held.days(line, given)
        told = list(held.astray)
    try:
        return [DAYS.index(b.day) for b in bars.daily(path, line)], told
    except LookupError:
        return [], told


def test_a_geared_funds_dollar_day_is_refused_and_a_true_move_of_its_index_is_kept(
    tmp_path: Path,
) -> None:
    """A dollar day in a 3x fund; a true day up 25% and back in a 5x fund; the same step on a day
    its index stood still; a run of two dollar days; a pence day. Each on a first load, and then
    on a day given later. The refused are named by line, day and reason, the others all kept."""
    flat = ("100",) * 5
    cases: tuple[tuple[Line, Line, tuple[str, ...], tuple[str, ...], list[int]], ...] = (
        (GOLD3, GOLD, flat, ("50", "50", "64", "50", "50"), [2]),
        (GOLD3, GOLD, flat, ("50", "50", "39.06", "50", "50"), [2]),
        (GOLD3, GOLD, flat, ("50", "64", "64", "50", "50"), [1, 2]),
        (GOLD3, GOLD, flat, ("50", "50", "5000", "50", "50"), [2]),
        (GOLD3, GOLD, ("100", "100", "102", "102", "102"), ("50", "50", "67.8", "53", "53"), [2]),
        (TECH5, TECH, ("100", "100", "105", "100", "100"), ("4", "4", "5", "3.81", "3.81"), []),
        (TECH5, TECH, flat, ("4", "4", "5", "4", "4"), [2]),
    )
    for n, (line, index, moves, closes, bad) in enumerate(cases):
        good = [i for i in range(5) if i not in bad]
        first = _store(tmp_path / f"{n}first", index, *moves)
        kept, told = _entered(first, line, _days(*closes))
        assert kept == good, (n, told)
        assert len(told) == len(bad) and all(line.symbol in t for t in told), told
        assert all(str(DAYS[i]) in " ".join(told) for i in bad)
        later = _store(tmp_path / f"{n}later", index, *moves)
        week = _days(*closes)
        _entered(later, line, [week[i] for i in range(5) if i not in (bad or [2])])
        assert _entered(later, line, [week[i] for i in bad or [2]])[0] == good, n


def test_a_step_nothing_tells_apart_is_not_kept_and_the_brokers_own_unit_stands(
    tmp_path: Path,
) -> None:
    """No index held and nobody traded (a traded one is kept); an American share whose day was
    wide enough for either; one whose day was not; a first load half in each unit: none is
    guessed at. The broker's own bar, its unit read from its listing, is kept."""
    step = ("10", "10", "12.8", "12.8", "12.8")
    bare = _store(tmp_path / "bare", None)
    week = _days("10", "10", "12.8", "10", "10")
    assert _entered(_store(tmp_path / "traded", None), CHIP2, week)[0] == [*range(5)]
    week[2] = Bar(DAYS[2], *(Decimal("12.8"),) * 4, 0)
    kept, told = _entered(bare, CHIP2, week)
    assert kept == [0, 1, 3, 4] and "no index held" in told[0] and "told apart" in told[0]
    assert _entered(_store(tmp_path / "ours", None), CHIP2, _days(*step), bars.Source.IBKR)[0] == [
        *range(5)
    ]
    for name, high, words in (("wide", "115", "either"), ("calm", "101", "in dollars")):
        path = _store(tmp_path / name, None)
        with bars.writing(path, bars.Source.IBKR) as held:
            shares = _days(*("100",) * 5)
            even = Decimal(100)
            shares[2] = Bar(DAYS[2], even, Decimal(high), Decimal(99), even, 1000)
            held.days(CHIP, shares)
        kept, told = _entered(path, CHIP2, _days("10", "10", "12.8", "10", "10"))
        assert kept == [0, 1, 3, 4] and words in told[0], told
    half = _store(tmp_path / "half", GOLD, *("100",) * 5)
    kept, told = _entered(half, GOLD3, _days("50", "50", "64", "64", days=DAYS[:4]))
    assert kept == [] and len(told) == 4


def test_a_first_load_of_a_plain_fund_is_judged_with_the_pounds_rates_too(
    tmp_path: Path,
) -> None:
    """The night's load of a line never held: a plain pound fund's dollar day is refused by the
    one writer beside the days given either side of it, as a later day's is."""
    path = _store(tmp_path, None)
    given = _days("50", "50", "64", "50", "50")
    universe.keep(path, date(2026, 12, 12), [GOLD], lambda _line, _day: tuple(given))
    assert [b.close for b in bars.daily(path, GOLD)] == [Decimal(50)] * 4
