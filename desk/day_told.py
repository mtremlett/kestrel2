"""day_told - THE MONEY TOLD TO HIM BESIDE THE DAY'S PROFIT, NEVER IN IT: a fall from the book's
highest point (BIC-05), what the currency's move made apart from trading (BIC-04), and the
interest idle cash earned at the risk-free rate (BIC-03)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date
from decimal import Decimal
from pathlib import Path

from desk import book, day_money
from desk.day_parts import standing
from desk.lines import Line
from desk.orders import Settings
from desk.risk import fall_limit
from desk.store import Bar


def _peak_fall(root: Path, day: date, settings: Settings, tell: book.Tell | None) -> None:
    """A FALL FROM THE BOOK'S HIGHEST POINT AT THE GATE'S LIMIT IS TOLD TO HIM (BIC-05, AG-05): the
    profits of the records so far, summed, against their highest running total, judged by the
    gate's own figure and limit. The desk's new buys are refused from then, and stay refused:
    nothing reopens the gate but his word. Sales and stops still run."""
    if tell is None:
        return  #: nobody to tell: the records are not summed
    if fall_limit(standing(root, day), settings.capital, settings.peak_fall) is not None:
        fall = standing(root, day).fall
        tell(
            f"peak fall {day}",
            f"DRAWDOWN HALT: £{fall} below its high; new desk buys refused; sales and stops run.",
        )


def _currency(
    root: Path, archive: Mapping[Line, Sequence[Bar]], day: date, tell: book.Tell | None
) -> None:
    """BIC-04: what the closed trades so far owe to the currency's move, told apart from what
    they made by trading, and what the open holdings owe it; told only when there is some."""
    if tell is None:
        return
    split = day_money.fx_split(root, archive, day, book.pounds_per(root))
    if split is None:
        return  #: nothing has traded, or a fill's day's rate was never kept
    gain, trading, held = split
    if gain or held:
        tell(
            f"currency {day}",
            f"CURRENCY: £{gain} of the gross is the currency, £{trading} trading; "
            f"£{held:.2f} on open holdings.",
        )


#: BIC-03: the yearly rate idle cash is told to earn, and the Sharpe's risk-free rate (4%).
RISK_FREE = Decimal("0.04")


def _interest(
    root: Path,
    archive: Mapping[Line, Sequence[Bar]],
    day: date,
    settings: Settings,
    tell: book.Tell | None,
) -> None:
    """BIC-03: what the capital's idle cash earned at RISK_FREE from the first fill to this day,
    told once a day beside the profit, not in it: the day's profit must equal the ledger's and
    the broker's (day_parts reconcile), which interest is in neither. Only when positive."""
    if tell is None:
        return  #: nobody to tell: the sum (a read of every fill's day) is not made
    earned = day_money.idle_interest(
        root, archive, day, book.pounds_per(root), settings.capital, RISK_FREE
    )
    if earned is not None and earned > 0:
        first = min(f.day for f in book.fills(root))
        tell(f"interest {day}", f"INTEREST: £{earned:.2f} earned on idle cash since {first}.")
