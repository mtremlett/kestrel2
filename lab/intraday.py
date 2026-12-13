"""intraday - the opening range breakout on five-minute bars (Crabel, Day Trading with Short Term
Price Patterns and Opening Range Breakout, 1990), a research rule: it is in no desk mapping and
never trades until it passes the ladder. The range is the session's first six bars (30 minutes);
after them buy a close above its high, sell a close under its low, and be out at the last bar.

It also prices the intraday engine's trades for the ladder's rule (R-RUNNER-354): `priced` takes
a session's decisions, fills each at the NEXT bar's open (a decision on the session's last bar
fills nowhere: the position is forced out at that bar's close), sizes a buy as the first rung
does, and charges both legs by `orders.charges` in pounds; `judged` is rung.decide on
rung.standard_errors. No cost or verdict rule is written here.

SET INTRADAY (R-RUNNER-355): `judge_set` runs both rules on every line the store holds
five-minute bars for (the `held` table of market_live.db), every session it holds, enters every
trial in the register (lab/trials.py) before the first is judged, and writes
`ladder/sets/INTRADAY.md`, PRE-REVIEW until the blind review (R-RUNNER-40) is clean."""

from __future__ import annotations

import hashlib
import inspect
import sqlite3
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from contextlib import closing
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import ClassVar

from desk import bars as store
from desk import intraday, orders, venues
from desk.command import CAPITAL
from desk.intraday import IntradayDecision, IntradayRule, Span
from desk.lines import DEEP_LINES, LINES, Line
from desk.orders import Leg, Settings
from desk.rollup import Candle
from desk.strategy import Action, Decision, _Window, lower_band
from lab import history_bars, intraday_book, ladder, rung, trials, universe, verdict, verdict_parts
from lab.cell import Trade
from lab.rung import Answer, Priced, Rates

RANGE_BARS = 6  #: the opening range: the session's first six five-minute bars
BAND_BARS = 20  #: Bollinger's band: the session's last twenty five-minute closes


class OpeningRangeBreakout:
    """Crabel's opening range breakout on five-minute bars, a new session resetting the range."""

    span: ClassVar[Span] = Span.FIVE_MINUTES

    def __init__(self, venue: str = "LSE") -> None:
        self.venue = venue
        self.opened: datetime | None = None
        self.seen = 0
        self.high = self.low = Decimal(0)

    def step(self, bar: Candle, holding: bool) -> bool:
        """Shown the next bar after its close: whether to be in the market from here."""
        found = venues.open_at(self.venue, bar.start)
        if found is None:
            raise ValueError(f"{bar.start}: outside {self.venue}'s session")
        if found.open != self.opened:
            self.opened, self.seen, self.high, self.low = found.open, 0, bar.high, bar.low
        if self.seen < RANGE_BARS:
            self.seen += 1
            self.high, self.low = max(self.high, bar.high), min(self.low, bar.low)
            return False
        if bar.start + timedelta(minutes=self.span.value) >= found.close:
            return False
        return bar.close >= self.low if holding else bar.close > self.high


class IntradayMeanReversion:
    """Bollinger's bands (Bollinger on Bollinger Bands, 2001) on five-minute bars, 20 bars and 2
    deviations counted within the session: buy a close under the lower band, sell a close over
    the middle, be out at the last bar. Each session refills the band, holding nothing till full."""

    span: ClassVar[Span] = Span.FIVE_MINUTES

    def __init__(self, venue: str = "LSE") -> None:
        self.venue = venue
        self.opened: datetime | None = None
        self.closes = _Window(BAND_BARS)

    def step(self, bar: Candle, holding: bool) -> bool:
        """Shown the next bar after its close: whether to be in the market from here."""
        found = venues.open_at(self.venue, bar.start)
        if found is None:
            raise ValueError(f"{bar.start}: outside {self.venue}'s session")
        if found.open != self.opened:
            self.opened, self.closes = found.open, _Window(BAND_BARS)
        self.closes.add(bar.close)
        if not self.closes.full or bar.start + timedelta(minutes=self.span.value) >= found.close:
            return False
        mean = self.closes.mean()
        if holding:
            return bar.close <= mean
        return bar.close < lower_band(mean, self.closes.deviation())


def _leg(
    line: Line, rates: Rates, shares: int, leg: Leg, price: Decimal, day: date
) -> tuple[Decimal, orders.Charges]:
    """A leg's value in pounds and every cost of it, the line's quoted spread charged: a line
    with none is refused by name (`orders.charges`)."""
    at = rung.rate(line, rates, day)
    return shares * price * at, orders.charges(line, leg, shares, price, at, quoted=True)


def priced(
    line: Line,
    decisions: Sequence[IntradayDecision],
    bars: Sequence[Candle],
    rates: Rates,
    settings: Settings,
) -> tuple[Priced, ...]:
    """One session's trades, priced: a buy fills at the next bar's open, sized at the deciding
    bar's close; a sale likewise, or at the last bar's close when nothing comes after it."""
    if len(decisions) != len(bars):
        raise ValueError(f"{line.symbol}: {len(decisions)} decisions for {len(bars)} bars")
    made: list[Priced] = []
    buying: tuple[Candle, orders.Order] | None = None
    for n, (decision, bar) in enumerate(zip(decisions, bars, strict=True)):
        later = bars[n + 1] if n + 1 < len(bars) else None
        if decision.action is Action.BUY and later is not None and buying is None:
            fx = rung.rate(line, rates, later.start.date())
            day = Decision(decision.strategy, line.symbol, later.start.date(), Action.BUY)
            buying = (later, orders.size(day, line, bar.close, fx, settings, {}))
        last = later is None
        if buying is not None and (decision.action is Action.SELL or last):
            out, price = (bar, bar.close) if later is None else (later, later.open)
            (into, order) = buying
            held = (into.start.date(), out.start.date())
            paid, bought = _leg(line, rates, order.quantity, Leg.BUY, into.open, held[0])
            got, sold = _leg(line, rates, order.quantity, Leg.SALE, price, held[1])
            made.append(Priced(Trade(*held), order.quantity, paid, got, bought + sold, held, None))
            buying = None
    return tuple(made)


UNSERVED = "refused"  #: a row's trades column where the store could not serve the line whole


def unless_never(rows: Sequence[tuple[str, ...]], traded: Counter[str]) -> list[tuple[str, ...]]:
    """His 11 Dec ("Yes, unless never trades"): a line with no trade is THIN (`judged`), but a
    rule that traded on no line of the set, its code broken or its entry never met, is FAULT on
    every line it was judged on, so the set's table says so."""
    return [
        (*row[:3], Answer.FAULT.name, *row[4:])
        if not traded[row[0]] and row[2] != UNSERVED
        else row
        for row in rows
    ]


TAG = "INTRADAY"
QUESTION = (
    "set INTRADAY: does an intraday rule earn on a line the store holds five-minute bars for?"
)
HELD = "SELECT venue, symbol FROM held WHERE span = ?"
FAR = datetime(2100, 1, 1, tzinfo=UTC)
RULES: dict[str, Callable[[str], IntradayRule]] = {
    "opening_range_breakout": OpeningRangeBreakout,
    "intraday_mean_reversion": IntradayMeanReversion,
}


def lines(home: Path, span: str) -> tuple[Line, ...]:
    """The lines the store holds bars of the span for (five-minute here, one-minute for set
    SCALP), the desk's own first, then the research list's, as `history_bars.lines` reads the
    daily ones."""
    file = history_bars.database(home)
    if not file.is_file():
        raise FileNotFoundError(f"{file}: no live database to take the {span} set's lines from")
    with closing(sqlite3.connect(file)) as held:
        kept = set(held.execute(HELD, (span,)).fetchall())
    both = dict.fromkeys((*LINES, *universe.UNIVERSE))
    return tuple(line for line in both if (line.venue, line.symbol) in kept)


def trial(
    rules: Mapping[str, Callable[[str], IntradayRule]], rule: str, line: Line, span: str
) -> str:
    """A trial's name: the rule, the line and venue, the span's word and the hash of the rule's
    code, so a rule that is changed is new trials, never a free second look."""
    code = hashlib.sha256(inspect.getsource(rules[rule]).encode()).hexdigest()[:12]
    return f"{rule} {line.symbol} {line.venue} {span} {code}"


def table(home: Path, tag: str) -> Path:
    """The set's table, the mark of an earlier run."""
    return home / ladder.FOLDER / "sets" / f"{tag}.md"


def register(home: Path, tag: str, question: str, todo: Sequence[str]) -> Path:
    """The set's register, begun on its true first run only, with every trial of this run
    entered. One missing beside an earlier table is refused: begun again, its luck count would
    forget the earlier runs' trials (canon B6, as `lab/trawl.py` refuses)."""
    path = home / ladder.FOLDER / f"{tag}.trials.jsonl"
    if not path.exists():
        if (earlier := table(home, tag)).exists():
            raise RuntimeError(f"{tag}: {path} is missing but {earlier} holds an earlier run")
        path.parent.mkdir(parents=True, exist_ok=True)
        trials.start(path)
        trials.ask(path, question)
    trials.enter(path, question, todo)
    return path


def _line_trades(
    path: Path, rule: str, line: Line, rates: Rates, settings: Settings
) -> tuple[tuple[Priced, ...], tuple[date, ...]]:
    """Every session the store holds for the line, the rule run on each and its trades priced,
    with the sessions held."""
    held = store.five(path, line, store.EPOCH, FAR)
    made: list[Priced] = []
    sessions = tuple(sorted({b.start.date() for b in held}))
    for day in sessions:
        session = intraday.session(path, line, Span.FIVE_MINUTES, day)
        got = intraday.run(rule, RULES[rule](line.venue), line.venue, line.symbol, session)
        made += priced(line, [*got], session, rates, settings)
    return tuple(made), sessions


def written(
    home: Path,
    tag: str,
    question: str,
    entered: Path,
    head: Sequence[str],
    rows: Sequence[Sequence[str]],
) -> str:
    """Any set's table, written: its header, the rungs built, the question, the trials it is
    judged against and a row of cells per rule and line, the answer the fourth; said back as
    `<passed> passed, table <path>`."""
    out_file = table(home, tag)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    built = ladder.rungs_built()
    out = [f"# SET {tag} - {verdict_parts.STATUS}", "", f"rungs built: {built[0]} of {built[1]}"]
    out += ["", question, f"Each is judged against {trials.count(entered, question)} trials.", ""]
    out += ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    out += ["| " + " | ".join(row) + " |" for row in rows]
    out_file.write_text(chr(10).join(out) + chr(10), encoding="utf-8")
    passed = sum(row[3] == "PASS" for row in rows)
    return f"{passed} passed, table {out_file}"


POOL = "all lines pooled"
STARTED_LATE = (
    "left out"  #: a row's trades column where a line's bars begin after the set's first year
)


def _where(line: Line) -> str:
    return f"{line.symbol} ({line.venue})"


def _rule_rows(
    home: Path, rule: str, held: Sequence[Line], looks: int, rates: Rates
) -> tuple[list[tuple[str, ...]], int]:
    """One rule's rows and its trades: a line the store cannot serve whole or with no quoted spread
    is a row that says why, one whose bars begin after the first year of the set's lines is named
    and left out, and the rest pooled into one row of the rule's answer and the five checks."""
    path, settings, rows = history_bars.database(home), Settings(CAPITAL), list[tuple[str, ...]]()
    made: dict[Line, tuple[tuple[Priced, ...], tuple[date, ...]]] = {}
    for line in held:
        try:
            made[line] = _line_trades(path, rule, line, rates, settings)
        except (ValueError, LookupError) as refusal:
            rows.append((rule, _where(line), UNSERVED, str(refusal).replace("|", "/")))
    total = sum(len(trades) for trades, _ in made.values())
    year = min((days[0].year for _, days in made.values()), default=0)
    for line in [x for x, (_, days) in made.items() if days[0].year > year]:
        why = f"bars begin {made.pop(line)[1][0]}, after {year}"
        rows.append((rule, _where(line), STARTED_LATE, why))
    if not total:
        return [*rows, (rule, POOL, "0 trades", Answer.THIN.name)], 0
    verdicts = [intraday_book.verdict(rule, x, t, d[0], d[-1], TAG) for x, (t, d) in made.items()]
    sessions = {x: frozenset(d) for x, (_, d) in made.items()}
    try:
        said = intraday_book.row(
            TAG, rule, verdicts, looks, history_bars.reader(home), rates, sessions
        )
    except (ValueError, LookupError) as refusal:
        return [*rows, (rule, POOL, UNSERVED, str(refusal).replace("|", "/"))], total
    five = [said["rungs"][name][0] for name in verdict.FIVE]
    return [*rows, (rule, POOL, f"{said['trades']} trades", said["answer"], *five)], total


def judge_set(home: Path, rates: Rates) -> str:
    """Set INTRADAY: both rules on each deep line the store holds five-minute bars for, every rule
    and line entered as a trial first, the table written and
    `SET INTRADAY: <n> rules, <passed> passed, table <path>` said."""
    held = [x for x in lines(home, store.FIVE) if x in DEEP_LINES]
    todo = [(rule, line) for rule in RULES for line in held]
    named = [trial(RULES, rule, line, "five-minute") for rule, line in todo]
    entered = register(home, TAG, QUESTION, named)
    traded, rows = Counter[str](), list[tuple[str, ...]]()
    for rule in RULES:
        got, traded[rule] = _rule_rows(home, rule, held, len(todo), rates)
        rows += got
    head, rows = ("rule", "line", "trades", "answer", *verdict.FIVE), unless_never(rows, traded)
    return f"SET {TAG}: {len(RULES)} rules, {written(home, TAG, QUESTION, entered, head, rows)}"
