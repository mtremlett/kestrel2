"""judge_catalogue_tries - EVERY RULE AND SETTING EVER TRIED, FOR A CATALOGUE RULE'S LUCK MARK.

One list of tries: each rule of the research book, each setting its rows file, the daily rules,
every other rule the board takes, the board's eight strategies and the frozen list's
(`search_door`), every faithful card written as a row and every other setting of it ever `tried`,
run or not, each once, and any other rule on record that it is handed, once more each. A card that
is an exact copy of a rule of the list (its row's `copies`) is one try with it. Its count goes to
`judge_tries.mark`: the mark is the four strategies' or higher. The same list is the ledger the
real-money mark is worked out from (`real_money`, RB-1057), fixed before a batch is judged."""

from __future__ import annotations

from collections.abc import Iterable

from lab import card_rows, judge_catalogue, judge_tries, rulebook, search_door, variants
from lab.judge_holdings import AT_MONTH_ENDS_TAIL
from lab.judge_rung_market import BATCH_MARK
from lab.judge_strategies import EIGHT, THE_FOUR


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
    made = {judge_tries.Try(name, ()) for name in names}
    for card, row in card_rows.rows(card_rows.CARDS).items():
        copies = row.says.get("copies", ())
        if isinstance(copies, str) or not names & set(copies):  #: a sentence is a note, no copy
            made.add(judge_tries.Try(card, ()))
        made |= {judge_tries.Try(card, (("setting", s),)) for s in row.says.get("tried", ())}
    return tuple(sorted(made, key=lambda t: (t.rule, t.settings)))


def ledger(extra: Iterable[judge_tries.Try] = ()) -> int:
    """How many strategies were ever tried, whichever of them is asked about: the whole list, the
    four's month-end forms with it, and any `extra` on record."""
    month_ends = (f"{name}{AT_MONTH_ENDS_TAIL}" for name in THE_FOUR)
    return judge_tries.count((*extra, *tried(month_ends)))


def real_money(extra: Iterable[judge_tries.Try] = (), searched: int = 1) -> float:
    """THE MARK FOR REAL MONEY: the strictest count, 5% shared over the whole `ledger`, or over the
    `searched` settings a row was picked from where they are more (a find's, the ledger counted in
    them), never under the mark that stood before it."""
    return max(BATCH_MARK, judge_tries.shared(max(searched, ledger(extra))))
