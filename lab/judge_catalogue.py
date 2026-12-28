"""judge_catalogue - A CATALOGUE RULE AS THE BOARD'S PLAIN HOLDINGS.

A rule of the research catalogue speaks of one line; here it is run on each of the board's ten
funds (the cash fund last) by the ladder's one way of running a rule on a line (`lab.cell`), and
what it holds after each close becomes a ninth of the account in each risky fund it is in, nothing
in cash, the rest idle. A day's holding reads that day and the days before it only. Beside the
book's rules it takes Grimes's ten setups, run the same way by the desk's one engine, and the
board's other four strategies, which say their own weights. Any other name, and a rule the funds'
daily bars cannot feed, is refused by its name with the reason."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from decimal import localcontext
from enum import Enum

import numpy as np
from numpy.typing import NDArray

from desk.grimes import GRIMES
from desk.intraday import ZOO_RULES
from desk.lines import LINES
from desk.store import Bar
from desk.strategy import ARITHMETIC, WIRING, Action, _run
from lab import cell, rulebook
from lab.intraday import UNSET_RULES
from lab.intraday_names import INTRADAY_NAMES
from lab.judge_book import FULL, How
from lab.judge_sources import MONTH_TURN, SOURCE_OF
from lab.judge_strategies import KINDS, OTHER_FOUR, RISKY, _at_month_ends
from lab.spec import Holding, Reads

Grid = NDArray[np.int64]

#: said of Grimes's ten wherever they are shown: his 22 Nov ruling (docs/DECISIONS.md) has them
#: "never A-GATE, never promoted"; the board may judge them, and only his words lift the label
NOT_EVIDENCE = "machinery test, not evidence"


def machinery_test(name: str) -> bool:
    """Whether the rule is a machinery test by his ruling: judged and shown, never promoted, given
    a paper ticket or counted for the A-GATE, whatever the board says of it."""
    return name in GRIMES


def label(name: str) -> str:
    """The label a rule's row carries, or nothing."""
    return f"; {NOT_EVIDENCE}" if machinery_test(name) else ""


class Unfed(ValueError):
    """A rule the funds' daily bars cannot feed: skipped by name, never a fault inside the rule."""


class Lacks(Enum):
    """Why the board cannot judge a rule, one word a class of reason."""

    MINUTES = "it decides on bars of minutes, the funds' are daily"
    OPENS = "it is held {}, not from one close to a later one"
    MARKET = "it reads {} bars, not a fund's own"
    WIRING = "it is kept to test the desk's wiring, never a candidate"
    FROZEN = "it is of the frozen strategy list and {}"
    UNKNOWN = "no rule of the desk is called so"


def lacks(name: str) -> tuple[Lacks, str] | None:
    """The class of reason the funds' daily bars cannot feed the rule, and its words, or None."""
    if name in OTHER_FOUR or name in GRIMES:
        return None
    if name in WIRING:
        return Lacks.WIRING, Lacks.WIRING.value
    book = rulebook.rules()
    if (
        name in ZOO_RULES
        or name in INTRADAY_NAMES
        or name in UNSET_RULES
        or name in set(book) - set(rulebook.daily())
    ):
        return Lacks.MINUTES, Lacks.MINUTES.value
    if name not in book:
        return Lacks.UNKNOWN, Lacks.UNKNOWN.value
    spec = rulebook.specs().get(name)
    if spec is None:
        return None
    if spec.reads is not Reads.OWN:  #: SPY means SPY: none of the ten funds stands for an index
        return Lacks.MARKET, Lacks.MARKET.value.format(spec.reads.value)
    if spec.holding is not Holding.NEXT_OPEN:
        return Lacks.OPENS, Lacks.OPENS.value.format(spec.holding.value)
    return None


def refusal(name: str) -> str | None:
    """Why the funds' daily bars cannot feed the rule, or None."""
    why = lacks(name)
    return why and why[1]


def fed() -> tuple[str, ...]:
    """Every rule the funds' daily bars can feed, by name, the board's own first four apart."""
    names = {*rulebook.daily(), *GRIMES, *OTHER_FOUR}
    return tuple(sorted(name for name in names if lacks(name) is None))


def _setup(name: str, bars: Sequence[Bar]) -> list[bool]:
    """Whether one of Grimes's setups is in the market after each bar, by the desk's engine: they
    are in no book the ladder's cell reads."""
    held, inside = [], False
    with localcontext(ARITHMETIC):
        for said in _run(name, GRIMES[name](), LINES[0].symbol, bars):
            inside = said.action is Action.BUY or (inside and said.action is Action.HOLD)
            held.append(inside)
    return held


def _inside(name: str, bars: Sequence[Bar]) -> list[bool]:
    """Whether the rule is in the market after each of one fund's bars."""
    if name in GRIMES:
        return _setup(name, bars)
    return cell._held(cell.Cell(name, LINES[0], bars[0].day, bars[-1].day), bars)


def _own_weights(name: str, funds: Sequence[Sequence[Bar]]) -> Grid:
    """What one of the board's other four decides at each close, on the closes in whole pence; one
    its author ran at month-ends only at a month's last close."""
    pence = np.array([[float(b.close) for b in bars] for bars in funds]).T * 100
    days = [bar.day for bar in funds[0]]
    dates = np.array(days, dtype="datetime64[D]")
    decided = OTHER_FOUR[name](np.asarray(np.round(pence), dtype=np.int64), dates)
    if SOURCE_OF[name].our_timing != MONTH_TURN:
        return decided
    return _at_month_ends(decided, dates)


def trades(
    name: str, funds: Sequence[Sequence[Bar]], closes: Grid, days: Sequence[date]
) -> tuple[How | None, str]:
    """How the book trades a rule its `decided` answered, and the row's words for it (RB-480): at
    the open after the close it decides at, as its catalogue row says (every rule `lacks` lets by;
    one with no row of its own too, as `lab.rung` fills it), the day's close standing in for an
    open not held inside its day. The board's other four have no such row: at the close."""
    if (why := refusal(name)) is not None:
        raise Unfed(f"{name} is refused: {why}")
    if name in OTHER_FOUR:
        return None, ""
    fills, none = closes.copy(), set[date]()
    for fund, bars in enumerate(funds):
        held = {b.day: b.open for b in bars if 0 < b.low <= b.open <= b.high}
        none |= set(days) - set(held)
        for row, day in enumerate(days):  #: by its own day, never its place in its fund's list
            if day in held:
                fills[row, fund] = max(1, round(held[day] * 100))
    said = f", at the close on {len(none)} day{'s' * (len(none) > 1)} with none" if none else ""
    return How(fills=fills), f"; traded at the next open{said}"


def decided(name: str, funds: Sequence[Sequence[Bar]]) -> Grid:
    """A day by fund grid of basis points of the account: a ninth in each risky fund the rule is in
    after that close, the cash fund never held; one of the other four's, its own weights."""
    if len(funds) != KINDS:
        raise Unfed(f"{name}: {len(funds)} funds, the board has {KINDS}")
    if (why := refusal(name)) is not None:
        raise Unfed(f"{name} is refused: {why}")
    days = len(funds[0])
    for fund, bars in enumerate(funds):
        if len(bars) != days:
            raise Unfed(f"{name}: fund {fund} has {len(bars)} days, not {days}")
    if name in OTHER_FOUR:
        return _own_weights(name, funds)
    return weights(name, funds)


def weights(name: str, funds: Sequence[Sequence[Bar]]) -> Grid:
    """The same of one rule or of any one setting of it (`row[settings]`), nothing asked of whether
    the funds can feed it: the walk's own settings are asked here, their row asked before."""
    held = np.zeros((len(funds[0]), KINDS), dtype=np.int64)
    for fund, bars in enumerate(funds[:RISKY]):
        held[:, fund] = np.array(_inside(name, bars), dtype=np.int64) * (FULL // RISKY)
    return held
