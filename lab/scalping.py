"""scalping - rules on one-minute bars (VwapReversion below), research: in no desk mapping
and never trade until it passes the ladder. The idea is Pradeep Bonde's "momentum burst"
(Stockbee, 2010s, taught on daily bars: a few days' sharp move on range that carries on a few
more); here it is worked on the one-minute bars of a session, an adaptation that is ours. Buy
when the close has risen over the last LOOKBACK bars by more than BURST times their average
range; sell after HOLD_BARS bars held or a close under the entry bar's low; be out at the
session's last bar. A new session empties the window.

SET SCALP (R-RUNNER-358): `judge_set` runs both rules on every line the store holds one-minute
bars for, every session it holds, enters every trial in the register first, and writes
`ladder/sets/SCALP.md` (PRE-REVIEW) with each line's round-trip cost and the edge it needs."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Sequence
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import ClassVar

from desk import bars as store
from desk import intraday, venues
from desk.command import CAPITAL
from desk.intraday import IntradayRule, Span
from desk.lines import Line
from desk.orders import Settings
from desk.rollup import Candle
from lab import history_bars, rung
from lab import intraday as lab_intraday
from lab.intraday import UNSERVED, judged, priced
from lab.rung import Priced, Rates

LOOKBACK = 3  #: bars the rise is measured over
BURST = Decimal(2)  #: how many average ranges the rise must exceed
HOLD_BARS = 10  #: bars a position is kept, the entry bar not counted
BELOW_VWAP = Decimal("0.01")  #: how far under the VWAP, as a fraction of it, a close is bought


def _session(venue: str, bar: Candle) -> venues.Hours:
    """The venue's session the bar falls in; a bar outside any is an error."""
    found = venues.open_at(venue, bar.start)
    if found is None:
        raise ValueError(f"{bar.start}: outside {venue}'s session")
    return found


class MomentumBurst:
    """Bonde's momentum burst on one-minute bars, a new session resetting the window."""

    span: ClassVar[Span] = Span.ONE_MINUTE

    def __init__(self, venue: str = "LSE") -> None:
        self.venue = venue
        self.opened: datetime | None = None
        self.window: list[Candle] = []
        self.held = 0
        self.stop = Decimal(0)  #: the entry bar's low

    def step(self, bar: Candle, holding: bool) -> bool:
        """Shown the next bar after its close: whether to be in the market from here."""
        found = _session(self.venue, bar)
        if found.open != self.opened:
            self.opened, self.window = found.open, []
        self.window = [*self.window, bar][-(LOOKBACK + 1) :]
        if bar.start + timedelta(minutes=self.span.value) >= found.close:
            return False
        if holding:
            self.held += 1
            return self.held < HOLD_BARS and bar.close >= self.stop
        if len(self.window) <= LOOKBACK or not self._burst():
            return False
        self.held, self.stop = 0, bar.low
        return True

    def _burst(self) -> bool:
        """Whether the close rose over the window by more than BURST average ranges."""
        recent = self.window[1:]
        average = sum((b.high - b.low for b in recent), Decimal(0)) / LOOKBACK
        return self.window[-1].close - self.window[0].close > BURST * average


class VwapReversion:
    """A one-minute mean reversion to the session's VWAP, a new session resetting it. VWAP, the
    volume-weighted average price, is the institutional benchmark of Berkowitz, Logue and Noser
    ("The Total Cost of Transactions on the NYSE", Journal of Finance, 1988); trading a close
    back to it from BELOW_VWAP under is the common practitioner's use, the rule here ours.
    Buy a close that far under the VWAP, sell at or over it, be out at the session's last bar;
    a bar of no volume adds nothing to the VWAP."""

    span: ClassVar[Span] = Span.ONE_MINUTE

    def __init__(self, venue: str = "LSE") -> None:
        self.venue = venue
        self.opened: datetime | None = None
        self.worth = Decimal(0)  #: typical price times volume, summed over the session
        self.volume = 0

    @property
    def vwap(self) -> Decimal | None:
        """The VWAP of the bars seen this session, None until one has traded."""
        return self.worth / self.volume if self.volume else None

    def step(self, bar: Candle, holding: bool) -> bool:
        """Shown the next bar after its close: whether to be in the market from here."""
        found = _session(self.venue, bar)
        if found.open != self.opened:
            self.opened, self.worth, self.volume = found.open, Decimal(0), 0
        self.worth += (bar.high + bar.low + bar.close) / 3 * bar.volume
        self.volume += bar.volume
        vwap = self.vwap
        if vwap is None or bar.start + timedelta(minutes=self.span.value) >= found.close:
            return False
        return bar.close < vwap if holding else bar.close < vwap * (1 - BELOW_VWAP)


def edge_needed(cost: Decimal, trades: Sequence[Priced]) -> Decimal | None:
    """The gain per trade, before costs, the first rung needs to pass the trades seen: the
    round trip's cost plus T_PASS standard errors of their gains; None under two trades."""
    found = rung.mean_and_error([p.gain for p in trades])
    return None if found is None else cost + rung.T_PASS * found[1]


TAG = "SCALP"
QUESTION = "set SCALP: does a scalping rule earn on a line the store holds one-minute bars for?"
RULES: dict[str, Callable[[str], IntradayRule]] = {
    "momentum_burst": MomentumBurst,
    "vwap_reversion": VwapReversion,
}


def _line_trades(
    path: Path, rule: str, line: Line, rates: Rates, settings: Settings
) -> tuple[Priced, ...]:
    """Every session the store holds for the line, the rule run on each and its trades priced."""
    held = store.timed(path, line, "1m", store.EPOCH, lab_intraday.FAR)
    made: list[Priced] = []
    for day in sorted({b.start.date() for b in held}):
        session = intraday.session(path, line, Span.ONE_MINUTE, day)
        made_by = RULES[rule](line.venue)
        got = intraday.run(type(made_by).__name__, made_by, line.venue, line.symbol, session)
        made += priced(line, [*got], session, rates, settings)
    return tuple(made)


def _costs(trades: Sequence[Priced]) -> tuple[str, str]:
    """The round trip's cost, the first trade's own charges on the pounds it paid, and the edge
    needed, as percentages; a dash where there is no trade or fewer than two."""
    if not trades:
        return "-", "-"
    cost = trades[0].costs.total / trades[0].paid
    edge = edge_needed(cost, trades)
    return f"{cost:.4%}", "-" if edge is None else f"{edge:.4%}"


def judge_set(home: Path, rates: Rates) -> str:
    """Set SCALP: both rules on each line, the trials entered first, the table written through
    set INTRADAY's door and `SET SCALP: <n> rules, <passed> passed, table <path>` said. A line
    with too few trades is THIN, never a fail; one the store cannot serve whole is a row that
    says why."""
    held = lab_intraday.lines(home, "1m")
    todo = [(rule, line) for rule in RULES for line in held]
    named = [lab_intraday.trial(RULES, rule, line, "one-minute") for rule, line in todo]
    entered = lab_intraday.register(home, TAG, QUESTION, named)
    path, settings, traded = history_bars.database(home), Settings(CAPITAL), Counter[str]()
    rows: list[tuple[str, ...]] = []
    for rule, line in todo:
        where = f"{line.symbol} ({line.venue})"
        try:
            trades = _line_trades(path, rule, line, rates, settings)
            cost, edge = _costs(trades)
            traded[rule] += len(trades)
            rows.append((rule, where, f"{len(trades)} trades", judged(trades).name, cost, edge))
        except (ValueError, LookupError) as refusal:
            rows.append((rule, where, UNSERVED, str(refusal).replace("|", "/"), "-", "-"))
    rows = lab_intraday.unless_never(rows, traded)
    head = ("rule", "line", "trades", "answer", "round-trip cost", "edge needed")
    said = lab_intraday.written(home, TAG, QUESTION, entered, head, rows)
    return f"SET {TAG}: {len(RULES)} rules, {said}"
