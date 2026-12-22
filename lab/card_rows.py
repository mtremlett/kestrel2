"""card_rows - A FAITHFUL CARD AS A ROW OF DATA, READ BY ONE ENGINE.

A row is a file, `lab/cards/<id>.toml`, with no Python of its own: the funds it trades and reads,
when it decides, the gate, the score, how many it picks, what stands in when the gate is shut, the
fill its card names, and the card's own made-up test as its cases. Every part is from a closed list
and any other is refused by name, and so is a row whose cases do not come out as written. A
decision reads month-end closes up to its own, and holds nothing until every figure is known."""

from __future__ import annotations

import tomllib
from collections.abc import Collection, Mapping
from dataclasses import dataclass
from datetime import date
from itertools import pairwise
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray

from desk import venues
from lab.card_dates import Window
from lab.search_sums import month_ends

CARDS = Path(__file__).with_name("cards")  #: the rows, one file a card
Closes = NDArray[np.float64]  #: a day (or a month end) by fund read; nan before a fund is listed
Held = tuple[str, ...]  #: the funds read that a decision picked, in equal shares
YEAR_ROUND = frozenset(range(1, 13))
DECIDED_AT = {
    "month_end": YEAR_ROUND,
    "quarter_end": frozenset({3, 6, 9, 12}),
}  #: months decided at
FILLS = (
    "next_close",
    "next_open",
    "same_close",
)  #: the card's own words, never the engine's choice
ROW_NEEDS = {"card", "card_sha256", "lines", "when", "fill", "cases"}
ROW_MAY = {"family", "copies", "variant", "reads", "gate", "score", "pick", "map", "else"}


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

    @classmethod
    def parse(cls, name: str, raw: Mapping[str, Any]) -> Row:
        """The row a file describes, or a ValueError naming the card and what is wrong with it."""
        try:
            row = cls._made(name, raw)
            if not raw["cases"]:
                raise ValueError("cases: none, so nothing proves the row")
            for n, case in enumerate(raw["cases"]):
                row._hold(f"case {n}", case)
        except (AttributeError, TypeError, ValueError) as why:
            raise ValueError(f"{name}: {why}") from why
        return row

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
            if parts := raw.keys() & {"reads", "gate", "score", "pick", "map", "else"}:
                raise ValueError(f"a window holds its lines and takes no {sorted(parts)}")
        score = Score.parse(raw["score"]) if "score" in raw else None
        pick, other = raw.get("pick", {"top": len(lines), "of": raw["lines"]}), raw.get("else")
        _only("pick", pick, {"top"}, {"of"})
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
            otherwise=_among("else", other["best"], reads) if isinstance(other, Mapping) else (),
            traded=traded,
            fill=fill,
        )

    def decide(self, closes: Closes, days: tuple[date, ...]) -> Closes:
        """A day by line, the share of the account wanted after each close, from the closes of the
        funds read; the days are the exchange's sessions, and no later one changes an answer."""
        if closes.shape != (asked := (len(days), len(self.reads))):
            raise ValueError(f"{self.name}: closes are {closes.shape}, its days and funds {asked}")
        held = np.zeros((len(days), len(self.lines)))
        if isinstance(self.when, Window):
            held[self.when.held(days)] = 1 / len(self.lines)
            return held
        ends, now = np.flatnonzero(month_ends(days)), Held()
        for at, (day, until) in enumerate(pairwise([*ends, len(days)])):
            if days[day].month in self.when:
                now = self._chosen(closes[ends], at, days[day].month, now)
            for fund in now:
                held[day:until, self.lines.index(self.traded.get(fund, fund))] += 1 / len(now)
        return held

    def _chosen(self, closes: Closes, at: int, month: int, now: Held) -> Held:
        """What one month end picks: a tie keeps what is held, else the fund listed first."""
        asked = [c for c in self.gate if month in c.months]
        figures = [c.score.at(closes, at - c.ago)[c.fund] for c in asked]
        scores = self.score.at(closes, at) if self.score else np.zeros(len(self.reads))
        if not np.isfinite([*figures, *scores]).all():
            return ()
        met = [figure > c.over for figure, c in zip(figures, asked, strict=True)]
        if not (all(met) if self.every else any(met)):
            return self._best(self.otherwise, scores, now)[:1]
        return self._best(self.among, scores, now)[: self.top]

    def _best(self, funds: Held, scores: Closes, now: Held) -> Held:
        """The funds, best score first."""
        if self.score is None:
            return funds
        return tuple(sorted(funds, key=lambda f: (-scores[self.reads.index(f)], f not in now)))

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
            if wish:
                funds = _among(f"{which} wants", wish.split(), self.lines)
                row[[self.lines.index(fund) for fund in funds]] = 1 / len(funds)
        held = self.decide(closes, tuple(ends[: len(closes)]))
        if not np.allclose(held, wanted):
            said = [" ".join(np.array(self.lines)[row > 0]) for row in held]
            raise ValueError(f"{which} holds {said}, not {case['wants']} at the last of them")
        for fund, score in case.get("scores", {}).items():
            got = (
                self.score.at(closes, len(closes) - 1)[self.reads.index(fund)] if self.score else 0
            )
            if round(float(got), 4) != score:
                raise ValueError(f"{which} scores {fund} {got:.4f}, not {score}")


def rows(folder: Path = CARDS) -> dict[str, Row]:
    """Every row of the folder by its card's id; one that is wrong stops the reading by its name."""
    return {
        path.stem: Row.parse(path.stem, tomllib.loads(path.read_text("utf-8")))  # bounded: one row
        for path in sorted(folder.glob("*.toml"))
    }
