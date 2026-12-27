"""judge_holdings - one strategy's own holdings as the board hands them to every rung's file."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from typing import NamedTuple

import numpy as np
from numpy.typing import NDArray

from lab import judge_book, judge_strategies
from lab.judge_rung import BOOK_PENCE

PART_HELD = 0.5  #: of what a book has at risk on the day its usual pound is: less is a day idle
AT_MONTH_ENDS_TAIL = " at month ends"  #: a name's tail asking for its author's month-end form


class Holdings(NamedTuple):
    """A strategy by name, the closes it is judged on (the cash fund last) and their days."""

    name: str
    closes: NDArray[np.int64]
    days: tuple[date, ...]

    @property
    def how(self) -> judge_book.How | None:
        """How it trades where its card says other than the close, on these days alone."""
        rule = judge_strategies.REGISTERED.get(self.name)
        how = None if rule is None else rule.how
        return how and how.days(slice(len(self.closes)))

    @property
    def warm(self) -> int:
        """The sessions it needs before its first decision."""
        rule = judge_strategies.REGISTERED.get(self.name)
        return judge_strategies.WARM_UP if rule is None else rule.warm

    @property
    def whole(self) -> Holdings:
        """The same strategy over all the history it is held for, what a crash is read on: a card
        judged from the year it was printed still traded, and fell, before it. Any other, itself."""
        name = self.name + judge_strategies.ALL_HISTORY
        rule = judge_strategies.REGISTERED.get(name)
        return self if rule is None else Holdings(name, rule.closes, rule.days)

    def book(
        self, capital: int, costs: judge_book.Costs, held: NDArray[np.int64] | None = None
    ) -> judge_book.Book:
        """Its one daily book: every rung that needs one asks for it here, so none can judge a
        strategy at a price it does not trade at; or that of what it would have `held` at another
        setting, traded alike."""
        held = self.held() if held is None else held
        return judge_book.run(self.closes, held, capital, costs, how=self.how)

    def held(self) -> NDArray[np.int64]:
        """The shares the strategy holds in each line on each day."""
        base = self.name.removesuffix(AT_MONTH_ENDS_TAIL)
        if base == self.name:
            return judge_strategies.held(self.name, self.closes)
        if base not in judge_strategies.THE_FOUR:
            raise ValueError(f"{self.name}: only the four are held at month ends")
        if not self.days:
            raise ValueError(f"{self.name}: needs the sessions' own days, one a close, rising")
        dates = np.array(self.days, dtype="datetime64[D]")
        return judge_strategies.held(base, self.closes, dates)

    def own_book(self, held: NDArray[np.int64] | None = None) -> tuple[judge_book.Book, int]:
        """Its daily book, the part of the account it asks no line to hold, and no more than no line
        holds (one may stand over its ask; a fixed sum asks nothing of the account, so what it holds
        is what is used), paid the cash fund's (the last line's) daily gain, less that same gain on
        the whole account; what it `held` told, that book's; and its trades: the days its holdings
        changed. So cash alone comes out at nothing, a full book is paid nothing. Beside go the days
        it had its usual part at risk in lines but cash: idle money in the cash line, in none or in
        a sliver of another fund alike."""
        closes = self.closes
        held = self.held() if held is None else held
        book = self.book(BOOK_PENCE, judge_book.Costs(), held)
        cash = np.zeros(len(closes))
        cash[1:] = closes[1:, -1] / closes[:-1, -1] - 1
        idle = np.zeros(len(closes))
        within = (np.array(book.held) * closes).sum(axis=1) / np.array(book.equity)
        fixed = self.how is not None and self.how.fixed
        used = within if fixed else np.maximum(held.sum(axis=1) / judge_book.FULL, within)
        idle[1:] = 1 - used[:-1]  #: overnight, from the last close
        shares = book.held
        trades = sum(a != b for a, b in zip(shares[1:], shares[:-1], strict=True)) + any(shares[0])
        risky = (np.array(shares) * closes)[:, :-1].sum(axis=1) / np.array(book.equity)
        at_risk = np.concatenate(([0.0], risky[:-1]))  #: held at a close, so it moves the next day
        if self.how is not None and self.how.fills is not None:
            at_risk = np.maximum(at_risk, risky)
        usual = float(at_risk @ at_risk) / max(float(at_risk.sum()), 1e-12)
        exposed = at_risk > max(PART_HELD * usual, 1e-12)
        paid = replace(book, returns=book.returns + idle * cash - cash, exposed=exposed)
        return paid, int(trades)
