"""judge_again - A RULE DECIDED AGAIN: on its first sessions alone, so one that peeks at a later day
answers otherwise and is caught; and at every other setting it was searched over, so the walk can
choose its setting anew each year (RB-1059). It holds the one answer to what a name decides
(`decide`), read by the board, the ranking, the ticket and the traded lines alike. And A CARD
THAT DECIDES FROM A CLOSE is judged at that close and at the next open, the worse kept
(`stand`)."""

from __future__ import annotations

import tomllib
from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from datetime import date
from math import inf
from pathlib import Path
from types import ModuleType
from typing import TYPE_CHECKING

import numpy as np
from numpy.typing import NDArray

from desk.lines import TAG, Line
from desk.store import Bar
from lab import (
    card_board,
    card_rows,
    judge_book,
    judge_catalogue,
    judge_final,
    judge_london,
    judge_strategies,
    rulebook,
    search_door,
    variants,
)
from lab.card_dates import Window
from lab.judge_strategies import Again

if TYPE_CHECKING:
    from lab import judge_job

Grid = NDArray[np.int64]
Door = Callable[[Line], Sequence[Bar]]
FEWEST_SETTINGS = 3  #: under this many there is no stretch to choose the middle of
#: the cards whose authors trade the close they decide on; no file, none is on it
AT_ITS_CLOSE = Path(__file__).with_name("cards_at_close.toml")
AT_BOTH = "; judged at its own close and at the next open, the worse kept"
#: a card's two answers, the worst first
WORST_FIRST = (
    judge_final.Verdict.REFUSED,
    judge_final.Verdict.UNPROVEN,
    None,  #: no answer yet
    judge_final.Verdict.PAPER_TRIAL,
    judge_final.Verdict.PASSED,
)


def _decisions(
    name: str, funds: Sequence[Sequence[Bar]], closes: Grid, days: Sequence[date]
) -> Grid:
    """What a name decides after each close, a day by fund."""
    if name in judge_strategies.THE_FOUR:
        return judge_strategies.THE_FOUR[name](closes)
    if name in search_door.names():  #: the frozen list's, made with the sessions' days
        return search_door.decided(name, closes, tuple(days))
    return judge_catalogue.decided(name, funds)


def decide(
    name: str, funds: Sequence[Sequence[Bar]], closes: Grid, days: Sequence[date]
) -> tuple[Grid, judge_book.How | None, str]:
    """THE ONE ANSWER to what a name decides and how its book trades it, with the row's words: read
    by the board, the ranking, the ticket and the traded lines, so none can book it otherwise."""
    made = _decisions(name, funds, closes, days)
    if name in judge_strategies.THE_FOUR or name in search_door.names():
        return made, None, ""
    return made, *judge_catalogue.trades(name, funds, closes, days)


def searched(name: str) -> Mapping[str, tuple[str, ...]]:
    """Every setting a rule was searched over, by its own name, each with those one step away from
    it in one setting alone: a ranged row's variants, or the settings filed beside a rule as rules
    of their own. None for a rule of one setting."""
    base = name.partition("[")[0]
    spec = rulebook.specs().get(base)
    if spec is None or not spec.ranges:
        filed = [n for n in judge_catalogue.fed() if n == base or n.startswith(f"{base}[")]
        if len(filed) < FEWEST_SETTINGS or base not in filed:
            return {}
        return {n: tuple(filed[1:]) if n == base else (base,) for n in filed}
    steps = [list(values) for values in spec.ranges.values()]
    made = {
        tuple(
            row.index(value) for row, value in zip(steps, one.setting, strict=True)
        ): one.spec.name
        for one in variants.variants(spec)
    }
    return {
        named: tuple(
            other
            for spot, other in made.items()
            if sum(abs(a - b) for a, b in zip(at, spot, strict=True)) == 1
        )
        for at, named in made.items()
    }


def rule(name: str, funds: Sequence[Sequence[Bar]], closes: Grid, days: Sequence[date]) -> Again:
    """A board's rule as it is decided again: on its first sessions, each fund's bars cut there; at
    another setting, on them all."""

    def cut(sessions: int) -> Grid:
        known = [bars[:sessions] for bars in funds]
        return _decisions(name, known, closes[:sessions], days[:sessions])

    return Again(cut, searched(name), lambda setting: judge_catalogue.weights(setting, funds))


class Cut:
    """A price door that knows nothing after its last day, but of the fund told `whole`."""

    def __init__(self, door: judge_job.Once, last: date, whole: str) -> None:
        self._door, self._last, self._whole = door, last, whole

    def __call__(self, line: Line) -> Sequence[Bar]:
        return self._known(line, self._door(line))

    def traded(self, line: Line) -> Sequence[Bar]:
        """The line's bars as traded, to the same day."""
        return self._known(line, self._door.traded(line))

    def _known(self, line: Line, bars: Sequence[Bar]) -> Sequence[Bar]:
        if line.symbol.removesuffix(TAG) == self._whole:
            return bars
        return [bar for bar in bars if bar.day <= self._last]


def card(name: str, door: Door, days: Sequence[date]) -> Again:
    """A faithful card's row as it is decided again: read whole from a door cut after a session. Its
    cash fund, where the row never reads it, is left whole: it decides nothing, and a grid that
    begins before the fund did (SHY, 2002) asks its first price for the cash of those years."""
    from lab import judge_job  #: it reads the board, which reads this file

    once = judge_job.Once(door)
    row = card_rows.one(name, card_rows.CARDS)
    cash = "" if card_board.CASH in (*row.lines, *row.reads) else card_board.CASH

    def cut(sessions: int) -> Grid:
        return card_board.read(name, Cut(once, days[sessions - 1], cash)).decided

    return Again(cut)


def _at_own_close_alone(row: card_rows.Row) -> bool:
    """Whether a card is judged at its own close only: it does not trade there at all, or its days
    are the calendar's, known beforehand, or the list holds its author's words for this very card."""
    calendar = isinstance(row.when, Window) and row.rule is None and row.pair is None
    if row.fill != "same_close" or calendar:
        return True
    if not AT_ITS_CLOSE.is_file():
        return False
    listed = tomllib.loads(AT_ITS_CLOSE.read_text(encoding="utf-8"))  # bounded: a short list
    said = listed.get(row.name, {})
    raw = (card_rows.CARDS / f"{row.name}.toml").read_text(encoding="utf-8")  # bounded: one row
    return bool(said.get("says")) and said.get("card_sha256") == tomllib.loads(raw)["card_sha256"]


def _at_next_open(row: card_rows.Row, door: Door, fed: card_board.Fed) -> card_board.Fed:
    """The same decisions filled at the next open; `Waits` for an open that cannot be believed. It
    reads the row's prices by `card_board`'s own hands: that file is in every frozen card's mark, so
    it is used and not changed."""
    whole = fed.whole or fed
    market, cash = card_board.MARKET, card_board.CASH
    lines = [market, *(f for f in row.lines if f not in (market, cash)), cash]
    held = {f: card_board._bars(door, f, True) for f in lines}
    for fund in lines:
        card_board._opens(fund, held[fund], card_board._bars(door, fund, False))
    opens = card_board._priced(held, lines, whole.days, door, card_board._market(row))[1]
    later = replace(row, fill="next_open")
    said = card_board._said(later, whole.days)
    how = card_board._how(later, opens)
    return card_board._judged(later, replace(whole, same_close=False, how=how, said=said))


def stand(name: str, door: Door, fed: card_board.Fed, command: ModuleType) -> card_board.Fed:
    """Put a card where every rung reads it, and give what it is judged on: its own close's fill,
    or, for a card that decides from a close, the worse of that and the next open's, by the ladder's
    answer and then the luck figure."""
    from lab import judge_board  #: it reads this file

    again = card(name, door, fed.days)
    read = judge_london.read_by(name, door, command)

    def put(one: card_board.Fed) -> card_board.Fed:
        one.register(name)
        judge_strategies.told_again(name, again, read)
        return one

    def worth(one: card_board.Fed) -> tuple[int, float]:
        put(one)
        try:
            got = judge_board.asked_whole(name, one.closes, one.days)
        except judge_board.Hung:  #: the row then says it hung, and is given no answer
            return -1, -inf
        luck = got.said.get(judge_final.LUCK)
        figure = -inf if luck is None or luck.figure is None else luck.figure
        return WORST_FIRST.index(got.final and got.final.verdict), figure

    row = card_rows.one(name, card_rows.CARDS)
    if _at_own_close_alone(row):
        return put(fed)
    worse = min((fed, _at_next_open(row, door, fed)), key=worth)
    return put(replace(worse, said=worse.said + AT_BOTH))
