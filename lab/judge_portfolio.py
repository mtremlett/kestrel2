"""judge_portfolio - MANY SMALL EDGES JUDGED AS ONE ACCOUNT, `python -m lab.judge_portfolio` (his
21 Dec "market rung on the whole portfolio", RB-407; RB-465: the route for edges too weak alone).

THE ONE MEMBERSHIP RULE, fixed before any count and counted as one try: at the start of each year
after the fifth, every strategy ever tried whose own figure on the days BEFORE it is at the paper
trial's floor (2.0) is a member for that year, at equal risk, its risk read on the year before each
day. Members are never picked on days they are then judged on: the best of many lucky ones, picked
on the very days judged, would pass with no edge at all. Nothing is borrowed.

The judged days pass at the marks already ruled: luck's for one try (3.16), and the market rung's
(2.0) past the market, past holding and past the 200-day rule, both at the portfolio's own risk.
A pass that one member carries, or that is under two independent bets, is told as that and is no
portfolio. It is told and nothing more: no strategy's verdict, size or ticket is read from it."""

from __future__ import annotations

import os
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import NamedTuple

import numpy as np
from numpy.typing import NDArray

from lab import (
    history_bars,
    judge_board,
    judge_final,
    judge_luck,
    judge_results,
    judge_rung_market,
    judge_top,
    judge_tries,
)
from lab.judge_holdings import Holdings
from lab.worlds import YEAR

Days = NDArray[np.float64]  #: a daily gain over cash, after costs
FIRST_YEARS = 5  #: the years members are only ever chosen on
RULES_TRIED = 1  #: how many ways of choosing members were ever tried: the one above
AVERAGE_DAYS = 200  #: of the 200-day rule: the market held over its mean close of so many days
FEWEST_BETS = 2.0  #: independent bets under which a pass is one bet, not a portfolio


class Said(Enum):
    """The portfolio's answer."""

    PASSED = "passed as a portfolio"
    ONE_BET = "one bet, no portfolio"
    NO = "not passed"


class Plain(NamedTuple):
    """What anyone can do with no strategy, each over cash; `rule` is the 200-day rule's."""

    market: Days
    holding: Days
    rule: Days


@dataclass(frozen=True)
class Read:
    """The judged days' errors above cash and past each yardstick; the independent bets, the days
    each member was held, and who it rests on."""

    errors: float
    past_market: float
    past_holding: float
    past_rule: float
    bets: float
    members: dict[str, int]
    rests_on: tuple[str, ...]

    @property
    def said(self) -> Said:
        """The answer at the marks already ruled; a figure that is no number never passes."""
        left = dict(judge_rung_market.MARKET_MARKS)["left"]
        past = (self.past_market, self.past_holding, self.past_rule)
        if not (self.errors >= judge_tries.mark(RULES_TRIED) and all(p >= left for p in past)):
            return Said.NO
        whole = self.bets >= FEWEST_BETS and not self.rests_on
        return Said.PASSED if whole else Said.ONE_BET


def over_average(market: Days, known: Days) -> Days:
    """The 200-day rule's days: the market's own when its close before the day (`known`) stood over
    the mean of the last `AVERAGE_DAYS`, else cash; charged nothing, the harder yardstick."""
    sums = np.cumsum(np.concatenate(([0.0], known)))
    over = np.zeros(len(known), dtype=bool)
    mean = (sums[AVERAGE_DAYS:] - sums[:-AVERAGE_DAYS]) / AVERAGE_DAYS
    over[AVERAGE_DAYS - 1 :] = known[AVERAGE_DAYS - 1 :] > mean
    return np.where(over, market, 0.0)


def errors(days: Days) -> float:
    """Widened errors the mean day stands above nothing; none for days that do not move."""
    if len(days) < 3 or np.ptp(days) <= 1e-12 * float(np.abs(days).max()):
        return 0.0
    return judge_luck.stand(days)


def _risk(books: Days) -> Days:
    """Each member's own risk on each day: the spread of its `YEAR` days before it, never the day
    itself nor a later one; nothing in the first year."""
    first = np.zeros((YEAR, books.shape[1]))
    one, two = (np.vstack([first[:1], np.cumsum(x, axis=0)]) for x in (books, books**2))
    var = (two[YEAR:-1] - two[: -YEAR - 1]) / YEAR - ((one[YEAR:-1] - one[: -YEAR - 1]) / YEAR) ** 2
    risk = np.sqrt(np.where(var > 1e-14, var, 0.0))  #: under a tenth of a millionth: rounding
    return np.vstack([first, risk])


def chosen(books: Days) -> NDArray[np.bool_]:
    """Who is a member on each day: `books` a column a strategy, chosen at each year's start on the
    days before it alone."""
    out = np.zeros(books.shape, dtype=bool)
    for start in range(FIRST_YEARS * YEAR, len(books), YEAR):
        figure = [errors(books[:start, i]) for i in range(books.shape[1])]
        out[start : start + YEAR] = np.array(figure) >= judge_final.TRIAL_FLOOR
    return out


RESIZE = 0.002  #: SCRATCH: a leg's cost, on the whole part moved, as if every member were fully invested


def parts(risk: Days, member: NDArray[np.bool_]) -> Days:
    """SCRATCH: each member's part of the account: one over its risk, a risk under the members'
    middle one that day read as the middle one, so an idle member never gets more than an ordinary
    one and none over two equal shares; the parts sum to the whole."""
    live = member & (risk > 0)
    part = np.zeros_like(risk)
    rows = live.any(axis=1)
    if rows.any():
        seen = np.where(live[rows], risk[rows], np.nan)
        part[rows] = np.nan_to_num(1.0 / np.maximum(seen, np.nanmedian(seen, axis=1, keepdims=True)))
        part[rows] /= part[rows].sum(axis=1, keepdims=True)
    over = part.max(axis=1) - 2.0 / np.maximum(live.sum(axis=1), 2)
    assert (over <= 1e-9).all(), "a member over two equal shares"
    return part


def joined(books: Days, member: NDArray[np.bool_]) -> tuple[Days, float]:
    """The members as one account, each at equal risk and their parts summing to the whole of it,
    all cash on a day with none; and its independent bets: the square of the risk its parts would
    have if they all moved as one over the risk it has (copies: one; ten unalike: ten)."""
    risk = _risk(books)
    part = parts(risk, member)
    moved = np.abs(np.diff(part, axis=0, prepend=0.0)).sum(axis=1)  #: SCRATCH: re-sizing, charged
    days = ((part * books).sum(axis=1) - RESIZE * moved)[FIRST_YEARS * YEAR :]
    alike = np.asarray((part * risk).sum(axis=1)[FIRST_YEARS * YEAR :], dtype=np.float64)
    spread = float(days.var())
    return days, float((alike**2).mean()) / spread if spread > 0 else 0.0


def _past(days: Days, other: Days) -> float:
    """Errors past a yardstick held at the portfolio's own risk, never above its full size."""
    risk = float(other.std())
    return errors(days - other * min(1.0, float(days.std()) / risk if risk > 0 else 1.0))


def judge(books: Mapping[str, Days], plain: Plain) -> Read:
    """Every strategy tried, each its whole daily book, chosen, joined and read on the years after
    the fifth. Refused by name when days do not line up or one is no number."""
    every = {**books, **{f"plain {n}": x for n, x in plain._asdict().items()}}
    lengths = {n: len(x) for n, x in every.items()}
    if not books or len(set(lengths.values())) > 1 or min(lengths.values()) <= FIRST_YEARS * YEAR:
        raise ValueError(f"over {FIRST_YEARS} years on one set of days are needed: {lengths}")
    blank = [n for n, x in every.items() if not np.isfinite(x).all()]
    if blank:
        raise ValueError(f"a day that is no number: {', '.join(blank)}")
    names, table = tuple(books), np.column_stack(list(books.values()))
    member = chosen(table)
    days, bets = joined(table, member)
    market, holding, rule = (x[FIRST_YEARS * YEAR :] for x in plain)
    link = float(np.cov(days, market)[0, 1] / market.var(ddof=1)) if market.var() > 0 else 0.0
    held = {n: int(member[:, i].sum()) for i, n in enumerate(names) if member[:, i].any()}
    without = {n: errors(joined(table, member & (np.array(names) != n))[0]) for n in held}
    return Read(
        errors(days),
        errors(days - link * market),
        _past(days, holding),
        _past(days, rule),
        bets,
        held,
        tuple(n for n, left in without.items() if left < judge_final.TRIAL_FLOOR),
    )


def words(got: Read, tried: int) -> str:
    """The one line told."""
    mark, left = judge_tries.mark(RULES_TRIED), dict(judge_rung_market.MARKET_MARKS)["left"]
    rests = f", resting on {', '.join(got.rests_on)}" if got.rests_on else ""
    return (
        f"PORTFOLIO of {len(got.members)} of {tried} tried: {got.said.value}{rests}; "
        f"errors above cash {got.errors:.2f} (mark {mark:.2f}), past the market "
        f"{got.past_market:.2f}, holding {got.past_holding:.2f} and the 200-day rule "
        f"{got.past_rule:.2f} (mark {left:.2f}); {got.bets:.1f} independent bets; told only"
    )


def main(data: Path) -> int:
    """Every strategy the board ever kept an answer for, whatever it said, judged as one."""
    lines, whole = judge_top._funds(history_bars.reader(data))
    closes = judge_board._whole({ln.symbol: b for ln, b in zip(lines, whole, strict=True)}, lines)
    days = tuple(b.day for b in whole[0])
    moves = np.vstack([np.zeros((1, closes.shape[1])), closes[1:] / closes[:-1] - 1])
    over, known = moves - moves[:, -1:], np.concatenate((closes[:1, 0], closes[:-1, 0]))
    books: dict[str, Days] = {}
    for name in judge_results.newest(data):
        if skipped := judge_board._catalogue(name, whole, closes, days):
            sys.stdout.write(skipped + "\n")
            continue
        books[name] = Holdings(name, closes, days).own_book()[0].returns
    rule = over_average(over[:, 0], known.astype(np.float64))
    got = judge(books, Plain(over[:, 0], over.mean(axis=1), rule))
    sys.stdout.write(words(got, len(books)) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(Path(os.environ["KESTREL2_DATA"])))
