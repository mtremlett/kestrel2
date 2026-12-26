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
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from typing import ClassVar
from zoneinfo import ZoneInfo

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

RANGE_MINUTES = 30  #: the opening range: the session's first thirty minutes, whatever the bar
BAND_BARS = 20  #: Bollinger's band: the session's last twenty closes, of whatever span


class OpeningRangeBreakout:
    """Crabel's opening range breakout on five-minute bars, a new session resetting the range."""

    span: ClassVar[Span] = Span.FIVE_MINUTES

    @staticmethod
    def needs(span: Span) -> int:
        """The bars a session must hold for the rule to trade at all: its range, then one more."""
        return RANGE_MINUTES // span.value + 1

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
        if self.seen < RANGE_MINUTES // self.span.value:
            self.seen += 1
            self.high, self.low = max(self.high, bar.high), min(self.low, bar.low)
            return False
        if bar.start + timedelta(minutes=self.span.value) >= found.close:
            return False
        return bar.close >= self.low if holding else bar.close > self.high


class IntradayMeanReversion:
    """Bollinger's bands (Bollinger on Bollinger Bands, 2001) on bars of the span, 20 bars and 2
    deviations counted within the session: buy a close under the lower band, sell a close over
    the middle, be out at the last bar. Each session refills the band, holding nothing till full."""

    span: ClassVar[Span] = Span.FIVE_MINUTES

    @staticmethod
    def needs(span: Span) -> int:
        """The bars a session must hold: the band full, then one more before the closing bar."""
        del span  # the band is a count of bars, whatever their length
        return BAND_BARS + 1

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


MEND_ZONE = ZoneInfo("Europe/London")
BUY_AT, SELL_AT = time(11, 0), time(13, 30)  #: London clock times a bar's end is read against
MEND_STOP = Decimal("0.01")  #: the share under the buying close at which a close sells at once
MEND_MINUTES = 330  #: an LSE session from its 08:00 open to the 13:30 sale


class MorningMend:
    """A London-traded line on US shares bought at the close of the bar ending 11:00 London when
    that close is under the session's first open, sold at the close of the bar ending 13:30 or at
    the first close a hundredth or more under its buying close; nothing else (the 17 Dec find)."""

    span: ClassVar[Span] = Span.FIVE_MINUTES
    picked_from: ClassVar[int] = 34_335  #: the variants the 17 Dec search picked this from

    @staticmethod
    def needs(span: Span) -> int:
        """The bars a session must hold for the rule to trade at all: its open to the sale."""
        return MEND_MINUTES // span.value

    def __init__(self, venue: str = "LSE") -> None:
        self.venue = venue
        self.opened: datetime | None = None
        self.first = self.bought = Decimal(0)

    def step(self, bar: Candle, holding: bool) -> bool:
        """Shown the next bar after its close: whether to be in the market from here."""
        found = venues.open_at(self.venue, bar.start)
        if found is None:
            raise ValueError(f"{bar.start}: outside {self.venue}'s session")
        if found.open != self.opened:
            self.opened, self.first = found.open, bar.open
        end = (bar.start + timedelta(minutes=self.span.value)).astimezone(MEND_ZONE).time()
        if holding:
            return end < SELL_AT and bar.close > self.bought * (1 - MEND_STOP)
        if end == BUY_AT and bar.close < self.first:
            self.bought = bar.close
            return True
        return False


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
            paid, bought = rung.leg(
                line, rates, order.quantity, Leg.BUY, into.open, held[0], quoted=True
            )
            got, sold = rung.leg(line, rates, order.quantity, Leg.SALE, price, held[1], quoted=True)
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
        if not traded[row[0]] and row[2] not in (UNSERVED, NO_ROOM)
        else row
        for row in rows
    ]


TAG = "INTRADAY"
QUESTION = (
    "set INTRADAY: does an intraday rule earn on a line the store holds five-minute bars for?"
)
HELD = "SELECT venue, symbol FROM held WHERE span = ?"
FAR = datetime(2100, 1, 1, tzinfo=UTC)
RULES: dict[str, type[OpeningRangeBreakout] | type[IntradayMeanReversion] | type[MorningMend]] = {
    "opening_range_breakout": OpeningRangeBreakout,
    "intraday_mean_reversion": IntradayMeanReversion,
    "morning_mend": MorningMend,
}
WORDS = {  #: each span's word in a trial's name, the span the store holds it as, its own name
    Span.ONE_MINUTE: ("one-minute", "1m", "1m"),
    Span.FIVE_MINUTES: ("five-minute", store.FIVE, store.FIVE),
    Span.TEN_MINUTES: ("ten-minute", "1m", "10m"),
    Span.FIFTEEN_MINUTES: ("fifteen-minute", store.FIVE, "15m"),
    Span.THIRTY_MINUTES: ("thirty-minute", store.FIVE, "30m"),
}
NO_ROOM = "no room"  #: a row's trades column where a span's bars cannot fill the rule's band


def made(rule: str, venue: str, span: Span) -> IntradayRule:
    """The rule for the venue, deciding on bars of the span (its class carries the span)."""
    kind = RULES[rule]
    spanned: IntradayRule = type(kind.__name__, (kind,), {"span": span})(venue)
    return spanned


def minutes(venue: str) -> int:
    """How long the venue's session runs, read from a reference day of its published hours."""
    day = venues.sessions(venue, date(2026, 1, 5), date(2026, 1, 9))[0]
    found = venues.hours(venue, day)
    return int((found.close - found.open).total_seconds() // 60)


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
    forget the earlier runs' trials (canon B6)."""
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
    path: Path, rule: str, line: Line, rates: Rates, settings: Settings, span: Span
) -> tuple[tuple[Priced, ...], tuple[date, ...]]:
    """Every session the store holds for the line, the rule run on each at the span and its
    trades priced, with the sessions held."""
    held = (
        store.timed(path, line, "1m", store.EPOCH, FAR)
        if WORDS[span][1] == "1m"
        else store.five(path, line, store.EPOCH, FAR)
    )
    done: list[Priced] = []
    sessions = tuple(sorted({b.start.date() for b in held}))
    for day in sessions:
        session = intraday.session(path, line, span, day)
        got = intraday.run(rule, made(rule, line.venue, span), line.venue, line.symbol, session)
        done += priced(line, [*got], session, rates, settings)
    return tuple(done), sessions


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


def _needs(rule: str, span: Span) -> int:
    """The minutes of session the rule needs at the span: its bars, each as long as the span."""
    return RULES[rule].needs(span) * span.value


POOL = "all lines pooled"
STARTED_LATE = (
    "left out"  #: a row's trades column where a line's bars begin after the set's first year
)


def _where(line: Line) -> str:
    return f"{line.symbol} ({line.venue})"


def _rule_rows(
    home: Path, rule: str, held: Sequence[Line], looks: int, rates: Rates, span: Span
) -> tuple[list[tuple[str, ...]], int]:
    """One rule's rows and its trades: a line the store cannot serve whole or with no quoted spread
    is a row that says why, one whose bars begin after the first year of the set's lines is named
    and left out, and the rest pooled into one row of the rule's answer and the five checks. The
    row's rule is `<rule> <span>`: each rule and span its own book, row and trials."""
    path, settings, rows = history_bars.database(home), Settings(CAPITAL), list[tuple[str, ...]]()
    name = f"{rule} {span.value}m"
    done: dict[Line, tuple[tuple[Priced, ...], tuple[date, ...]]] = {}
    for line in held:
        try:
            done[line] = _line_trades(path, rule, line, rates, settings, span)
        except (ValueError, LookupError) as refusal:
            rows.append((name, _where(line), UNSERVED, str(refusal).replace("|", "/")))
    year = min((days[0].year for _, days in done.values()), default=0)
    for line in [x for x, (_, days) in done.items() if days[0].year > year]:
        why = f"bars begin {done.pop(line)[1][0]}, after {year}"
        rows.append((name, _where(line), STARTED_LATE, why))
    total = sum(len(trades) for trades, _ in done.values())
    if not total:
        return [*rows, (name, POOL, "0 trades", Answer.THIN.name)], 0
    verdicts = [
        intraday_book.verdict(rule, x, t, d[0], d[-1], TAG, WORDS[span][2])
        for x, (t, d) in done.items()
    ]
    sessions = {x: frozenset(d) for x, (_, d) in done.items()}
    try:
        said = intraday_book.row(
            TAG, rule, verdicts, looks, history_bars.reader(home), rates, sessions
        )
    except (ValueError, LookupError) as refusal:
        return [*rows, (name, POOL, UNSERVED, str(refusal).replace("|", "/"))], total
    five = [said["rungs"][key][0] for key in verdict.FIVE]
    return [*rows, (name, POOL, f"{said['trades']} trades", said["answer"], *five)], total


def judge_set(home: Path, rates: Rates) -> str:
    """Set INTRADAY: both rules at every span on each deep line the store holds the span's bars
    for, every rule, span and line entered as a trial first (a span whose session cannot fill the
    rule's band is named and left out, no trial), the table written and
    `SET INTRADAY: <n> rules, <passed> passed, table <path>` said."""
    todo = list[tuple[str, Span, list[Line]]]()
    rows, named, skipped = list[tuple[str, ...]](), list[str](), list[tuple[str, ...]]()
    for span, (word, kept, _) in WORDS.items():
        held = [x for x in lines(home, kept) if x in DEEP_LINES]
        for rule in RULES:
            short = [x for x in held if minutes(x.venue) < _needs(rule, span)]
            skipped += [
                (f"{rule} {span.value}m", _where(x), NO_ROOM, f"a session holds under {word} bars")
                for x in short
            ]
            use = [x for x in held if x not in short]
            if use:
                todo.append((rule, span, use))
                named += [trial(RULES, rule, x, word) for x in use]
    entered = register(home, TAG, QUESTION, named)
    traded = Counter[str]()
    for rule, span, use in todo:
        got, traded[f"{rule} {span.value}m"] = _rule_rows(home, rule, use, len(named), rates, span)
        rows += got
    head = ("rule", "line", "trades", "answer", *verdict.FIVE)
    rows = [*unless_never(rows, traded), *skipped]
    return f"SET {TAG}: {len(RULES)} rules, {written(home, TAG, QUESTION, entered, head, rows)}"
