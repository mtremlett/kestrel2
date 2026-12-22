"""judge_rung_years - the years rung of the new ladder: the yesterday-sign book's last five whole
calendar years together above nothing and none 2 errors or more below; a weak rung the row names.
On paper a no halves the size and refuses nothing (RB-504); for real money it refuses as before.
Placed third; its column is frozen in `placed()`."""

from __future__ import annotations

from datetime import date

from lab import judge_book, judge_years
from lab.judge_holdings import Holdings
from lab.judge_rung import Answer, Placed, Rung
from lab.judge_rung_luck import sign_book
from lab.worlds import Plant, World, dates

BAD_YEARS_KEEP = 0.5  #: what bad years leave of a paper size
YEARLY = {"dead": Plant(None, fault="dead"), "years-none": Plant(None)}
YEARLY |= {"years-edge": Plant(1.0), "years-four": Plant(1.0, years=4)}
#: an edge of 2.0 turned to a loss of -0.7 five years ago, none, a true 1.0, and four years only


def stands_years(book: judge_book.Book, days: tuple[date, ...], marks: dict[str, float]) -> bool:
    """The years rung on a book and the dates it is handed (made-up days or a fund's real sessions):
    its last five whole calendar years together stand above the floor (nothing) in errors and none
    of them is at the worst mark (-2) or below; fewer than five whole years: never a pass."""
    got = judge_years.read(book, days)
    last = [y.span.errors for y in got.years if y.whole][-judge_years.LAST_YEARS :]
    together = got.last_five.errors if got.last_five else None
    ok = all(e is not None and e > marks["worst"] for e in last)
    return together is not None and together > marks["floor"] and ok


def lasting(world: World, marks: dict[str, float]) -> bool:
    """The years rung's answer for a market: its sign book on the market's own days."""
    return stands_years(sign_book(world)[0], dates(world.returns.shape[1])[1:], marks)


def sized(size: float | None, stood: bool) -> float | None:
    """The size a strategy may trade on paper once its years are read: `size`, halved when they
    were bad; none named stays none."""
    return size if size is None or stood else size * BAD_YEARS_KEEP


YEARS_RUNG = Rung("years", (("floor", 0.0), ("worst", -2.0)), lasting, YEARLY)


def placed() -> Placed:
    """This rung in its place, its answers (no edge passes in 75 to 115 of 200, about half: fixed
    beforehand), the markets it owns and the words the row adds."""
    answers = {
        "dead": Answer(False, 0.8, 50),
        "years-none": Answer(True, 0.375, 200),
        "years-edge": Answer(True, 0.9, 200),
        "years-four": Answer(False, 1.0, 20),
    }
    return Placed(
        3,
        YEARS_RUNG,
        answers,
        {"dead": "years", "years-four": "years"},
        " [weak: no edge passes about half, never read alone]",
    )


def holdings(h: Holdings, marks: dict[str, float]) -> bool:
    """This rung asked of a strategy's own holdings: its own book, year by year."""
    return stands_years(h.own_book()[0], h.days, marks)
