"""eponymous_connors - Connors' rules, ported under the one template (SET 1 of the eponymous
strategies, R-RUNNER-60 and R-RUNNER-61). The paper desk does not trade them.

AUTHORS: Larry Connors and Cesar Alvarez. SOURCE: Short Term Trading Strategies That Work
(TradingMarkets, 2008), the chapter on the 2-period RSI. The book's rule, long only: buy at the
close when the close is above its 200-day simple average and the 2-day RSI closes under 10
(the book also tests under 5, which the desk's frozen `rsi2_pullback` takes); sell at the
close that is above the 5-day simple average.

AUTHOR'S TEST: US stocks (and the index ETFs), daily bars, roughly 1995 to 2007. The author's
published figure for the rule is NOT written here: this session had no copy of the book to
read it from, and a figure quoted from memory would be a guess. The ladder measures the rule
itself, after costs, on the desk's own data. Secondary sources (blogs and forums, undated here)
quote entry thresholds from 2 to 10 and exits on the 5-day or the 2-day average, so the
RANGE of the setting is 2 to 10; this port takes the book's own, under 10, and the 5-day exit.
Holding period: none. The rule sells on its own signal alone (a close over the 5-day average);
the book gives no day limit, so none is declared.

The %b rule (R-RUNNER-61) is the catalogue row `connors_percent_b` (lab/catalogue.toml).

The old desk is a quarry for the reading only; none of its code is copied.
"""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal

from desk.strategy import Rule, _Rsi2

NAME = "connors_rsi2"
#: the book's days of trend, days of exit and RSI to buy under; the %b book's Bollinger days
TREND, EXIT, ENTRY, WINDOW = 200, 5, 10, 20


class ConnorsRsi2(_Rsi2):
    """The book's rule: in above the 200-day average at a 2-day RSI under 10; out over the 5-day."""

    def __init__(self) -> None:
        super().__init__(trend=TREND, exit_length=EXIT, below=Decimal(ENTRY))


EPONYMOUS: Mapping[str, type[Rule]] = {NAME: ConnorsRsi2}
