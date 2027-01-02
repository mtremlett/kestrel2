"""card_rows - A FAITHFUL CARD AS A ROW OF DATA, READ BY ONE ENGINE.

A row is a file, `lab/cards/<id>.toml`, with no Python of its own: the funds it trades and reads,
when it decides, the gate, the score, how many it picks, what stands in when the gate is shut, the
fill, and the card's own made-up test as its cases. Every part is from a closed list, any other
refused by name, as is a row whose cases do not come out as written. A decision reads month-end
closes up to its own, and holds nothing until every figure is known. A row decided at
`every_close` names the spec book's blocks (`lab.spec`), no gate and no score, each fund held by
that rule on its own bars, or all of them by that rule on the bars of the one series its `signal`
names; `bars = "weekly"` shows the rule closed weeks; or, `against` a second fund it reads and never
trades, a rule of `lab.card_pairs`."""

from __future__ import annotations

import tomllib
from collections import deque
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from itertools import pairwise
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray

from desk import venues
from desk.store import Bar
from lab import block_weekly, block_weights, card_pairs
from lab.card_dates import Window
from lab.search_sums import month_ends
from lab.spec import PLACES, Spec, SpecRule

CARDS = Path(__file__).with_name("cards")  #: the rows, one file a card
Closes = NDArray[np.float64]  #: a day (or a month end) by fund read; nan before a fund is listed
Held = tuple[str, ...]  #: the funds read that a decision picked
Shares = dict[str, float]  #: each fund held and its share of the account
YEAR_ROUND = frozenset(range(1, 13))
DECIDED_AT = {
    "month_end": YEAR_ROUND,
    "quarter_end": frozenset({3, 6, 9, 12}),
}  #: months decided at
FILLS = ("next_close", "next_open", "same_close")  #: the card's words, never the engine's choice
BLOCK_RULE = "every_close"  #: the `when` of a row that names the spec book's blocks
PRICES = ("as_traded", "with_dividends")  #: what a row's signals read; its gains hold dividends
FIXED = "fixed"  #: a row's `sum`: the same cash a trade, never compounded; left out, compounding
ROW_NEEDS = {"card", "card_sha256", "lines", "when", "fill", "cases"}
ROW_SAYS = {"family", "copies", "variant", "tried", "prices", "judged_from", "sum"}
CHOOSING = {"reads", "gate", "score", "pick", "map", "else"}  #: how a row chooses among its funds
ROW_MAY = {*ROW_SAYS, *CHOOSING, "each", "weigh"}
RULE_PARTS = {*PLACES, "filters", "params"}  #: a daily row's rule, checked by the spec book
SIGNAL_PARTS = {
    "signal",
    "bars",
}  #: whose bars a daily row's rule is shown, and whether by the week
WEEKLY, A_WEEK = "weekly", 5  #: the one word for `bars`, and the most sessions a week has
PAIR_PARTS = {"against", "rule", "params"}  #: in their place, a rule that reads a second fund
A_MONTH = 21  #: sessions


def _only(what: str, raw: Any, needed: Collection[str], may: Collection[str] = ()) -> None:
    """Refuse a part that is no table, lacks a name it needs or holds one the list does not."""
    names = set(raw) if isinstance(raw, Mapping) else {repr(raw)}
    if wrong := (names - {*needed, *may}) | (set(needed) - names):
        raise ValueError(f"{what}: {sorted(wrong)} missing or unknown")


def _among(what: str, funds: Any, known: Collection[str]) -> Held:
    """A list of funds, each among the known, named once."""
    if not isinstance(funds, list) or not funds or len(set(funds)) < len(funds):
        raise ValueError(f"{what}: {funds!r} is empty or names one twice")
    if strange := set(funds) - set(known):
        raise ValueError(f"{what}: {sorted(strange)} not among {sorted(known)}")
    return tuple(funds)


def _whole(what: str, value: Any, low: int, high: int) -> int:
    """A whole number inside its range."""
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"{what}: {value!r} is no whole number from {low} to {high}")
    return value


@dataclass(frozen=True)
class Score:
    """A fund's gains over whole months, each look-back by its weight, over one divisor."""

    weights: Mapping[int, float]
    divide: float = 1

    @classmethod
    def parse(cls, raw: Any) -> Score:
        """`{ months = 3 }`, or `{ blend = { months = weight }, divide = 4 }`."""
        if isinstance(raw, Mapping) and set(raw) == {"months"}:
            return cls({_whole("score months", raw["months"], 1, 120): 1})
        _only("score", raw, {"blend", "divide"})
        blend = {_whole("score blend", int(n), 1, 120): w for n, w in raw["blend"].items()}
        return cls(blend, raw["divide"])

    def at(self, closes: Closes, end: int) -> Closes:
        """Every fund's score at a month end, not a figure where the history is too short."""
        if end < max(self.weights):
            return np.full(closes.shape[1], np.nan)
        gains = [w * (closes[end] / closes[end - n] - 1) for n, w in self.weights.items()]
        return np.asarray(np.sum(gains, axis=0) / self.divide, dtype=np.float64)


@dataclass(frozen=True)
class Condition:
    """One fund's score, `ago` month ends back, above a level; asked at the ends of `months`."""

    fund: int
    score: Score
    over: float
    ago: int
    months: frozenset[int]

    @classmethod
    def parse(cls, raw: Any, reads: Held, score: Score | None) -> Condition:
        """`{ gain = fund, months = 12, over = 0 }`, or `{ score = fund, over = 0 }` by the row's
        own score; either may name `ago` and, as `in`, the months it is asked at."""
        kind = "gain" if isinstance(raw, Mapping) and "gain" in raw else "score"
        _only("gate", raw, {kind, "over", *(["months"] if kind == "gain" else [])}, {"ago", "in"})
        own = Score.parse({"months": raw["months"]}) if kind == "gain" else score
        if own is None:
            raise ValueError("gate: asks a score and the row has none")
        months = frozenset(_whole("gate in", m, 1, 12) for m in raw.get("in", YEAR_ROUND))
        (fund,) = _among("gate", [raw[kind]], reads)
        return cls(
            reads.index(fund),
            own,
            raw["over"],
            _whole("gate ago", raw.get("ago", 0), 0, 120),
            months,
        )


@dataclass(frozen=True)
class Each:
    """Every line judged alone: a fixed `share` while its month end is over the mean of its last
    `months`, that one in; nothing under it; one that equals it keeps what it was."""

    months: int
    share: float | None  #: none where the row's calm weights say each fund's own

    @classmethod
    def parse(cls, raw: Any, lines: int, calm: bool = False) -> Each:
        """`{ over_average = 10, share = 0.2, equal = "keep" }`, no more than the whole account; no
        share in a row whose `weigh` gives them."""
        _only("each", raw, {"over_average", "equal"} | (set() if calm else {"share"}))
        share = raw.get("share")
        fits = calm or (type(share) is float and 0 < share * lines <= 1 + 1e-9)
        if raw["equal"] != "keep" or not fits:
            raise ValueError(f"each: {raw!r} keeps on a tie, its shares no more than the account")
        return cls(_whole("each over_average", raw["over_average"], 2, 120), share)

    def at(self, ends: Closes, at: int, now: Held, lines: Held) -> Held:
        """The lines held from one month end on; a line with too few month ends is not."""
        if at + 1 < self.months:
            return ()
        mean = ends[at + 1 - self.months : at + 1].mean(axis=0)
        over = zip(
            lines, ends[at] > mean, np.isclose(ends[at], mean, rtol=1e-12, atol=0), strict=True
        )
        return tuple(fund for fund, up, tie in over if (fund in now if tie else up))


@dataclass(frozen=True)
class Calm:
    """Funds weighed at a decision by one over the swing of their last `window` moves, by the month
    or by the day (`lab.block_weights`); their weights are no more than the whole account."""

    window: int
    monthly: bool

    @classmethod
    def parse(cls, raw: Any) -> Calm:
        """`{ calm = 12, by = "months" }`, or by `"days"`."""
        _only("weigh", raw, {"calm", "by"})
        if raw["by"] not in ("months", "days"):
            raise ValueError(f"weigh by: {raw['by']!r} is neither months nor days")
        return cls(_whole("weigh calm", raw["calm"], 2, 1000), raw["by"] == "months")

    @property
    def months(self) -> int:
        """The months its window reaches back, never too few."""
        return self.window if self.monthly else -(-self.window // A_MONTH)

    def shares(self, closes: Closes, ends: NDArray[np.int64], funds: Mapping[str, int]) -> Shares:
        """Each fund's share at the last of these month ends, from its column of the closes; none
        for any while one is too young to be weighed."""
        seen = (closes[ends] if self.monthly else closes[: ends[-1] + 1])[-self.window - 1 :]
        if len(seen) <= self.window or not np.isfinite(seen[:, list(funds.values())]).all():
            return {}
        read = {name: [Decimal(repr(float(p))) for p in seen[:, n]] for name, n in funds.items()}
        told = block_weights.weights(read, self.window)
        return {fund: float(weight) for fund, weight in told.items()}


@dataclass(frozen=True)
class Row:
    """A card as data. Made only by `Row.parse`."""

    name: str
    lines: Held  #: the funds traded, the columns of what it decides
    reads: Held  #: the funds read, the columns of the closes it is given
    when: Window | frozenset[int]
    every: bool  #: whether all of the gate must hold, or any one of it
    gate: tuple[Condition, ...]
    score: Score | None
    top: int
    among: Held  #: what is picked from while the gate holds
    otherwise: Held  #: what the best one is held of while it does not
    traded: Mapping[str, str]  #: a fund read and the fund bought for it, where they differ
    fill: str
    says: Mapping[str, Any]  #: its parts of `ROW_SAYS`, as written
    rule: Spec | None = None  #: a daily row's rule, each line's own
    pair: card_pairs.GrowingLead | None = None  #: or one that reads the last of `reads` beside it
    each: Each | None = None
    keeps: bool = True  #: whether a tie goes to the fund held
    calm: Calm | None = None  #: how the funds held are weighed, where not alike
    weekly: bool = False  #: whether a daily row's rule is shown closed weeks
    after: int = 0  #: how many of the best are passed over before `top` are taken

    @classmethod
    def parse(cls, name: str, raw: Mapping[str, Any]) -> Row:
        """The row a file describes, or a ValueError naming the card and what is wrong with it."""
        try:
            if not raw["cases"]:
                raise ValueError("cases: none, so nothing proves the row")
            if raw["when"] == BLOCK_RULE:
                return cls._paired(name, raw) if "against" in raw else cls._daily(name, raw)
            row = cls._made(name, raw)
            for n, case in enumerate(raw["cases"]):
                row._hold(f"case {n}", case)
        except (AttributeError, KeyError, TypeError, ValueError) as why:
            raise ValueError(f"{name}: {why}") from why
        return row

    @classmethod
    def _daily(cls, name: str, raw: Mapping[str, Any]) -> Row:
        """A row of the spec book's blocks, its cases asked by the book as it is made."""
        _only("row", raw, {*ROW_NEEDS, "params"}, {*ROW_SAYS, *RULE_PARTS, *SIGNAL_PARTS})
        if raw["fill"] not in FILLS:
            raise ValueError(f"fill {raw['fill']!r} is none of {FILLS}")
        if raw.get("bars", WEEKLY) != WEEKLY:
            raise ValueError(f"bars {raw['bars']!r} is not {WEEKLY!r}, the one word for it")
        lines = _among("lines", raw["lines"], raw["lines"])
        signal = _among("signal", [raw["signal"]], [raw["signal"]]) if "signal" in raw else lines
        if "signal" in raw and raw["stop"] != "no_stop":
            raise ValueError("stop: the signal's prices are not those paid, so they stop nothing")
        rule = {part: raw[part] for part in RULE_PARTS & raw.keys()}
        cases = [_bars(f"case {n}", case) for n, case in enumerate(raw["cases"])]
        return cls(
            name=name,
            lines=lines,
            reads=signal,
            when=YEAR_ROUND,
            every=True,
            gate=(),
            score=None,
            top=len(lines),
            among=lines,
            otherwise=(),
            traded={},
            fill=raw["fill"],
            says=_says(raw),
            rule=Spec.parse({"name": name, "source": raw["card"], "cases": cases, **rule}),
            weekly="bars" in raw,
        )

    @classmethod
    def _paired(cls, name: str, raw: Mapping[str, Any]) -> Row:
        """A row of a rule that reads a second fund, never traded, beside each of its lines."""
        _only("row", raw, {*ROW_NEEDS, *PAIR_PARTS}, ROW_SAYS)
        if raw["fill"] != "next_open":
            raise ValueError(f"fill {raw['fill']!r}: a pair's rule counts from the next_open paid")
        plain = {key: raw[key] for key in raw.keys() - PAIR_PARTS} | {"when": "month_end"}
        row = cls._made(name, {**plain, "reads": [*raw["lines"], raw["against"]]})
        return replace(row, pair=card_pairs.parse(raw))

    @classmethod
    def _made(cls, name: str, raw: Mapping[str, Any]) -> Row:
        """The row, each part held to the list, its cases not yet asked."""
        _only("row", raw, ROW_NEEDS, ROW_MAY)
        lines = _among("lines", raw["lines"], raw["lines"])
        reads = _among("reads", given := raw.get("reads", raw["lines"]), given)
        when, fill, gate = raw["when"], raw["fill"], raw.get("gate", {"all": []})
        if fill not in FILLS or (isinstance(when, str) and when not in DECIDED_AT):
            raise ValueError(
                f"fill {fill!r} or when {when!r} is none of {FILLS}, {sorted(DECIDED_AT)}"
            )
        if not isinstance(when, str):
            _only("when", when, {"window"})
        if parts := _idle_parts(raw):
            raise ValueError(f"a window or each holds its own lines and takes no {parts}")
        score = Score.parse(raw["score"]) if "score" in raw else None
        pick, other = raw.get("pick", {"top": len(lines), "of": raw["lines"]}), raw.get("else")
        _only("pick", pick, {"top"}, {"of", "ties", "after"})
        among = _among(
            "pick of", pick.get("of", list(reads)), reads if score or "pick" in raw else lines
        )
        if other not in (None, "idle"):
            _only("else", other, {"best"})
        if score is None and ("pick" in raw or isinstance(other, Mapping)):
            raise ValueError("pick or else: chooses by a score and the row has none")
        _only("gate", gate, set(), {"all"} if "all" in gate else {"any"})
        traded = raw.get("map", {})
        chosen = (*among, *(other["best"] if isinstance(other, Mapping) else ()))
        bought = lines if isinstance(when, Mapping) else {traded.get(fund, fund) for fund in chosen}
        if wrong := (set(bought) ^ set(lines)) | (set(traded) - set(reads)):
            raise ValueError(f"lines or map: {sorted(wrong)} never bought, not traded or not read")
        return cls(
            name=name,
            lines=lines,
            reads=reads,
            when=DECIDED_AT[when] if isinstance(when, str) else Window.parse(when["window"]),
            every="all" in gate,
            gate=tuple(Condition.parse(c, reads, score) for c in gate.get("all", gate.get("any"))),
            score=score,
            top=_whole("pick top", pick["top"], 1, len(among)),
            among=among,
            after=_whole("pick after", pick.get("after", 0), 0, len(among) - pick["top"]),
            otherwise=_among("else", other["best"], reads) if isinstance(other, Mapping) else (),
            traded=traded,
            fill=fill,
            says=_says(raw),
            each=Each.parse(raw["each"], len(lines), "weigh" in raw) if "each" in raw else None,
            calm=Calm.parse(raw["weigh"]) if "weigh" in raw else None,
            keeps=_ties(pick),
        )

    @property
    def warm(self) -> int:
        """The sessions of its funds it reads before it can first decide, never too few: a block's
        whole numbers added up."""
        if self.rule is not None:
            sets = (*self.rule.params.values(), *(params for _, params in self.rule.filters))
            most = max(sum(v for v in given.values() if isinstance(v, int)) for given in sets)
            return A_WEEK * (most + 1) if self.weekly else most  #: and the week it began in
        if self.pair is not None or isinstance(self.when, Window):
            return self.pair.warm if self.pair else 0
        looks = [max(c.score.weights) + c.ago for c in self.gate]
        looks += [max(self.score.weights)] if self.score else []
        looks += [self.each.months] if self.each else []
        looks += [self.calm.months] if self.calm else []
        return A_MONTH * (1 + max(looks, default=0))

    def asked(self, bars: Sequence[Sequence[Bar]], days: tuple[date, ...]) -> Closes:
        """`decide`, from the bars of the funds read: a daily rule is shown every bar of its own
        line, or of the row's one signal, from the first; any other the closes, not a figure before
        a fund's first day. A fund with no bar on one of the days since its first, or ending before
        they do, is refused by date: read as no wish, it would sell what is held and buy it back."""
        if len(bars) != len(self.reads):
            raise ValueError(f"{self.name}: {len(bars)} lists of bars for {list(self.reads)}")
        for name, held in zip(self.reads, bars, strict=True):
            has = {bar.day for bar in held}
            if lacking := [
                day for day in days if day not in has and (not held or day > held[0].day)
            ]:
                raise ValueError(
                    f"{self.name}: {name} has no bar on {lacking[0]}, {len(lacking)} in all"
                )
        if self.rule is None and self.pair is None:
            at = {day: n for n, day in enumerate(days)}
            closes = np.full((len(days), len(bars)), np.nan)
            for fund, held in enumerate(bars):
                closes[[at[b.day] for b in held], fund] = [float(b.close) for b in held]
            return self.decide(closes, days)
        wants = np.zeros((len(days), len(self.lines)))
        signalled = self.rule is not None and self.reads != self.lines
        shown = [bars[0]] * len(self.lines) if signalled else bars[: len(self.lines)]
        for line, held in enumerate(shown):
            said = self._stepped(held, bars[-1])
            wants[:, line] = [said.get(day, False) / len(self.lines) for day in days]
        return wants

    def _stepped(self, held: Sequence[Bar], other: Sequence[Bar]) -> dict[date, bool]:
        """A daily rule's answer after each bar of one line, a pair's read beside the `other`."""
        if self.rule is None:
            closes = {bar.day: bar.close for bar in other}
            return self.pair.wants(held, closes) if self.pair else {}
        rule, inside, said = SpecRule(self.rule), False, dict[date, bool]()
        told = deque(block_weekly.given(held) if self.weekly else ((b.day, b) for b in held))
        for bar in held:  #: between two weeks' answers the last one stands
            while told and told[0][0] <= bar.day:
                inside = rule.step(told.popleft()[1], inside)
            said[bar.day] = inside
        return said

    def decide(self, closes: Closes, days: tuple[date, ...]) -> Closes:
        """A day by line, the share of the account wanted after each close, from the closes of the
        funds read; the days are the exchange's sessions, and no later one changes an answer. A
        daily row reads whole bars (`asked`)."""
        if self.rule is not None or self.pair is not None:
            raise ValueError(f"{self.name}: a daily row is asked by its bars")
        if closes.shape != (asked := (len(days), len(self.reads))):
            raise ValueError(f"{self.name}: closes are {closes.shape}, its days and funds {asked}")
        held = np.zeros((len(days), len(self.lines)))
        if isinstance(self.when, Window):
            held[self.when.held(days)] = 1 / len(self.lines)
            return held
        ends, now, shares = np.flatnonzero(month_ends(days)), Held(), Shares()
        for at, (day, until) in enumerate(pairwise([*ends, len(days)])):
            if (month := days[day].month) in self.when:
                each, seen = self.each, closes[ends]
                now = (
                    each.at(seen, at, now, self.lines)
                    if each
                    else self._chosen(seen, at, month, now)
                )
                shares = self._shares(closes, ends[: at + 1], now)
            for fund, share in shares.items():
                held[day:until, self.lines.index(self.traded.get(fund, fund))] += share
        return held

    def _shares(self, closes: Closes, ends: NDArray[np.int64], now: Held) -> Shares:
        """What each fund picked is given: alike, or the share `each` names, or by its calm, among
        those picked or, where each is judged alone, among all, one not held leaving its idle."""
        if self.calm is None:
            alike = self.each.share if self.each and self.each.share else 1 / max(1, len(now))
            return dict.fromkeys(now, alike)
        among = self.lines if self.each else now
        weighed = self.calm.shares(closes, ends, {fund: self.reads.index(fund) for fund in among})
        return {fund: share for fund, share in weighed.items() if fund in now}

    def _chosen(self, closes: Closes, at: int, month: int, now: Held) -> Held:
        """What one month end picks: a tie keeps what is held, unless the row's `ties` go to the
        fund listed first, as they do when neither is held."""
        asked = [c for c in self.gate if month in c.months]
        figures = [c.score.at(closes, at - c.ago)[c.fund] for c in asked]
        scores = self.score.at(closes, at) if self.score else np.zeros(len(self.reads))
        if not np.isfinite([*figures, *scores]).all():
            return ()
        met = [figure > c.over for figure, c in zip(figures, asked, strict=True)]
        if not (all(met) if self.every else any(met)):
            return self._best(self.otherwise, scores, now)[:1]
        return self._best(self.among, scores, now)[self.after : self.after + self.top]

    def _best(self, funds: Held, scores: Closes, now: Held) -> Held:
        """The funds, best score first."""
        if self.score is None:
            return funds
        return tuple(
            sorted(funds, key=lambda f: (-scores[self.reads.index(f)], self.keeps and f not in now))
        )

    def _wished(self, which: str, wish: Any) -> list[float]:
        """Each line's share as a case writes it: the funds' names, or, of a row weighed by calm, a
        table of each fund with its share to four places."""
        funds = list(wish) if self.calm else wish.split()
        if not funds:
            return [0.0] * len(self.lines)
        held = _among(f"{which} wants", funds, self.lines)
        share = self.each.share if self.each and self.each.share else 1 / len(held)
        told = wish if self.calm else dict.fromkeys(held, share)
        return [told.get(fund, 0.0) for fund in self.lines]

    def _hold(self, which: str, case: Any) -> None:
        """Refuse the row unless it gives one of its own known answers."""
        if isinstance(self.when, Window):
            _only(which, case, {"from", "to", "trades"})
            days = venues.sessions("US", *(date.fromisoformat(case[k]) for k in ("from", "to")))
            turns = np.diff(self.when.held(days).astype(int), prepend=0)
            if (said := [str(days[n]) for n in np.flatnonzero(turns)]) != case["trades"]:
                raise ValueError(f"{which} trades at the closes of {said}, not {case['trades']}")
            return
        _only(which, case, {"first", "closes", "wants"}, {"scores"})
        _only(f"{which} closes", case["closes"], self.reads)
        closes = np.array([case["closes"][fund] for fund in self.reads], dtype=np.float64).T
        start = date.fromisoformat(f"{case['first']}-01")
        days = venues.sessions("US", start, date(start.year + 1 + len(closes) // 12, 12, 31))
        ends = [day for day, ends in zip(days, month_ends(days), strict=True) if ends]
        wanted = np.zeros((len(closes), len(self.lines)))
        for row, wish in zip(wanted[-len(case["wants"]) :], case["wants"], strict=True):
            row[:] = self._wished(which, wish)
        held = self.decide(closes, tuple(ends[: len(closes)]))
        if not np.allclose(held.round(4) if self.calm else held, wanted):
            said = [" ".join(np.array(self.lines)[row > 0]) for row in held]
            raise ValueError(f"{which} holds {said}, not {case['wants']} at the last of them")
        for fund, score in case.get("scores", {}).items():
            got = (
                self.score.at(closes, len(closes) - 1)[self.reads.index(fund)] if self.score else 0
            )
            if round(float(got), 4) != score:
                raise ValueError(f"{which} scores {fund} {got:.4f}, not {score}")


def _idle_parts(raw: Mapping[str, Any]) -> list[str]:
    """The parts that choose among funds, in a row whose window or `each` leaves nothing to choose;
    a window has no use for `each` either."""
    if not isinstance(raw["when"], str):
        return sorted(raw.keys() & {*CHOOSING, "each", "weigh"})
    return sorted(raw.keys() & CHOOSING) if "each" in raw else []


def _ties(pick: Mapping[str, Any]) -> bool:
    """Whether a tie goes to the fund held, as it does unless the row says to the one `listed`."""
    if (ties := pick.get("ties", "held")) not in ("held", "listed"):
        raise ValueError(f"pick ties: {ties!r} is neither held nor listed")
    return bool(ties == "held")


def _says(raw: Mapping[str, Any]) -> dict[str, Any]:
    """What a row says beside its rule, each part held to its form: `copies` written as a sentence
    is a note and names no rule."""
    says = {key: raw[key] for key in ROW_SAYS & raw.keys()}
    if says.get("prices", PRICES[0]) not in PRICES:
        raise ValueError(f"prices {says['prices']!r} is none of {PRICES}")
    if says.get("sum", FIXED) != FIXED:
        raise ValueError(f"sum {says['sum']!r} is not {FIXED!r}, the one word for it")
    if not isinstance(says.get("copies", ""), str):
        _among("copies", says["copies"], says["copies"])
    if type(more := says.get("tried", 0)) is int:  #: how many other settings, none of them named
        says["tried"] = [f"another {n + 1}" for n in range(_whole("tried", more, 0, 10_000))]
    if says["tried"]:
        _among("tried", says["tried"], says["tried"])
    if "judged_from" in says:
        says["judged_from"] = date.fromisoformat(says["judged_from"])
    return says


def _bars(which: str, case: Any) -> dict[str, Any]:
    """A daily row's case as the spec book reads one: `before`, so many bars at one close, their
    high and low as far `beyond` it as said, on which nothing is wanted; then each bar given, a bare
    close one that never moved."""
    given = "bars" if isinstance(case, Mapping) and "bars" in case else "closes"
    _only(which, case, {given, "wants"}, {"before"})
    flat = case.get("before", {"bars": 0, "close": 1})
    _only(f"{which} before", flat, {"bars", "close"}, {"beyond"})
    close, beyond = Decimal(str(flat["close"])), Decimal(str(flat.get("beyond", 0)))
    lead = _whole(f"{which} before", flat["bars"], 0, 1000)
    after = case["bars"] if given == "bars" else [[close] * 3 for close in case["closes"]]
    return {
        "bars": [[close + beyond, close - beyond, close]] * lead + list(after),
        "wants": [0] * lead + list(case["wants"]),
    }


def one(name: str, folder: Path = CARDS) -> Row:
    """One row of the folder by its card's id."""
    text = (folder / f"{name}.toml").read_text("utf-8")  # bounded: one row
    return Row.parse(name, tomllib.loads(text))


def rows(folder: Path = CARDS) -> dict[str, Row]:
    """Every row of the folder by its card's id; one that is wrong stops the reading by its name."""
    return {path.stem: one(path.stem, folder) for path in sorted(folder.glob("*.toml"))}
