"""judge_catalogue_tries - EVERY RULE AND SETTING EVER TRIED, FOR A CATALOGUE RULE'S LUCK MARK.

One list of tries: each rule of the research book, each setting its rows file, the daily rules,
every other rule the board takes, the board's eight strategies and the frozen list's
(`search_door`), run or not, each once, and any other rule on record that it is handed, once more
each. Its count goes to `judge_tries.mark`: the mark is the four strategies' or higher."""

from __future__ import annotations

from collections.abc import Iterable

from lab import judge_catalogue, judge_tries, rulebook, search_door, variants
from lab.judge_strategies import EIGHT


def tried(extra: Iterable[str] = ()) -> tuple[judge_tries.Try, ...]:
    """The tries: the book's rules, its filed settings, the daily rules, the other rules the board
    takes (Grimes's ten), the eight, the frozen list's and `extra`."""
    book = rulebook.specs()
    names = {
        *book,
        *rulebook.daily(),
        *judge_catalogue.fed(),
        *(v.spec.name for v in variants.family(book)),
        *EIGHT,
        *search_door.names(),
        *extra,
    }
    return tuple(judge_tries.Try(name, ()) for name in sorted(names))
