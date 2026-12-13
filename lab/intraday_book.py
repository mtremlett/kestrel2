"""intraday_book - a short-term rule's trades on every line, pooled into one first-rung verdict
and one book of dated pounds (LAD-01). No threshold, rung or cost rule is written here: the
verdict is `rung.verdict`'s, the pooling `basket.pool`'s, the costs the trades' own."""

from __future__ import annotations

from bisect import bisect_left, bisect_right
from collections import defaultdict
from collections.abc import Callable, Mapping, Sequence, Set
from datetime import date
from decimal import Decimal
from typing import Any

from desk import venues
from desk.command import CAPITAL
from desk.lines import Line
from desk.orders import Settings
from desk.spans import FIVE
from desk.store import Bar
from lab import basket, book_fall, cell, ladder, market, rung, stress
from lab.cell import Cell, Key
from lab.rung import Answer, Priced, Rates, Verdict


def verdict(
    rule: str,
    line: Line,
    trades: tuple[Priced, ...],
    first: date,
    last: date,
    data: str,
    span: str = FIVE,
) -> Verdict:
    """One line's priced trades of an intraday rule as a first-rung verdict, on bars of the span."""
    return rung.verdict(Key(Cell(rule, line, first, last, span=span), cell.LOADED, data), trades)


def days(verdicts: Sequence[Verdict]) -> dict[date, Decimal]:
    """Each day's pounds, earliest first: received less paid less every cost, summed over every
    trade of every line that day. A trade held past its day is refused by name: a book flat each
    night has no overnight gap."""
    book: defaultdict[date, Decimal] = defaultdict(Decimal)
    for one in verdicts:
        for p in one.trades:
            if p.held[0] != p.held[1]:
                where = f"{one.key.cell.strategy} on {one.key.cell.line.symbol}"
                raise ValueError(f"{where}: a trade held {p.held[0]} to {p.held[1]} is overnight")
            book[p.held[0]] += p.received - p.paid - p.costs.total
    return dict(sorted(book.items()))


def _replay(
    episode: stress.Episode,
    verdicts: Sequence[Verdict],
    book: Mapping[date, Decimal],
    have: Mapping[Line, Set[date]],
) -> stress.Replay:
    """The book's pounds on the episode's days over the lines, or untested (None): the book's first
    day is not before the episode's, its last is before it, or a line lacks a session of it."""
    first, last = min(book), max(book)
    shown = all(
        have[v.key.cell.line] >= set(venues.sessions(v.key.cell.line.venue, *_ends(episode)))
        for v in verdicts
    )
    if first >= episode.first or last < episode.last or not shown:
        return stress.Replay(episode, (), None)
    held = tuple(
        p for v in verdicts for p in v.trades if episode.first <= p.held[0] <= episode.last
    )
    made = sum(
        (pounds for d, pounds in book.items() if episode.first <= d <= episode.last), Decimal(0)
    )
    return stress.Replay(episode, held, made / len(verdicts))


def _ends(episode: stress.Episode) -> tuple[date, date]:
    """The episode's first and last day."""
    return episode.first, episode.last


def survived(
    verdicts: Sequence[Verdict],
    sessions: Sequence[date],
    name: str,
    have: Mapping[Line, Set[date]],
) -> tuple[Answer, tuple[Answer, str]]:
    """The stress answer and the survival of the pooled book: a `stress.Replay` of each episode, the
    book's pounds on its days over the lines; untested (None), never survived, where the book's
    first day is not before the episode's, its last is before the episode's, or a line lacks a
    session of it. `Stressed.judged`, and `book_fall.judge_book` on one `Held` a trade, the lesser
    of the two. A book flat each night has no overnight gap. The first answer is the stress's."""
    book = days(verdicts)
    if not book or not sessions or max(book) > sessions[-1]:
        raise ValueError(
            f"{name}: the market's {len(sessions)} sessions do not reach every day held"
        )
    place = Settings(CAPITAL).capital / Settings(CAPITAL).holdings
    episodes = tuple(_replay(e, verdicts, book, have) for e in stress.EPISODES)
    stood, why = stress.Stressed(basket.pool(verdicts), place, episodes, None).judged()
    first, last = min(book), max(book)
    window = sessions[max(bisect_left(sessions, first) - 1, 0) : bisect_right(sessions, last)]
    trades = [
        book_fall.Held(
            bisect_left(window, p.held[0]), (float((p.received - p.paid - p.costs.total) / place),)
        )
        for v in verdicts
        for p in v.trades
    ]
    said, because = book_fall.judge_book(trades, len(window), name)
    return stood, (
        min(stood, said),
        f"stress {stood.name}: {why}; resampled {said.name}: {because}",
    )


def row(
    tag: str,
    rule: str,
    verdicts: Sequence[Verdict],
    looks: int,
    bars: Callable[[Line], Sequence[Bar]],
    rates: Rates,
    have: Mapping[Line, Set[date]],
) -> dict[str, Any]:
    """The rule's pooled row: the five checks (`basket.row`) on the lines' verdicts, `looks` the
    trials the set entered, the market the first line's venue's (`ladder.MARKETS`), the book's
    days its own. A line or the market the store lacks is the reading's refusal."""
    beside = market.line_for(ladder.MARKETS[verdicts[0].key.cell.line.venue])
    bars_of_market = bars(beside)
    own = tuple((v.key.cell.line, bars(v.key.cell.line)) for v in verdicts)
    against = basket.Against(beside, bars_of_market, rates, days(verdicts), own)
    stressed, survival = survived(verdicts, [b.day for b in bars_of_market], rule, have)
    return basket.row(
        tag, rule, verdicts, looks, stressed, against, basket.LadderRungs(()), survival
    )
