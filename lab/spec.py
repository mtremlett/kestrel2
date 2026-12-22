"""spec - a strategy as data: a row naming its blocks (`lab.blocks`), their parameters, its
source and at least one known answer, built only by `Spec.parse`, which refuses a row that is
wrong in any way and says which part and why. `SpecRule` runs a spec as the desk's own Rule, so
the one engine decides on it as it decides on a Python rule.

A row: name, entry, exit, stop, filter (block names), params (per place), source and cases
(known answers: bars as [high, low, close] or whole, [open, high, low, close, volume], the wish
after each), and may carry ranges (per
place, a setting's values to try, lowest first, each held to its block; `lab.variants` makes
them; a range may be written { from, to, step }, expanded here once, and the row's order, as
"filter.n < filter.slow", keeps only the variants whose settings it holds), names no size (the
desk's sizer, `desk.orders.size`, sizes every trade; a row naming one is refused), may write its
filter as `filters`, 1 to 5 names all of which must hold (params["filters"] one per name, in
order; the first is its `filter`, the rest `filters`, never ranged), and may name its holding
(`Holding`: how the first rung, `lab.rung`, fills it; next_open if unnamed), and may name the
bars it reads (`Reads`: its line's own if unnamed; "ratio" names its `index` line), and the bar
it trades on (`span`: "1d" if unnamed, or "5m", which a session block needs; `made` builds its
rule declaring it). Out of the market it buys when its entry fires and its every filter allows;
in it, it sells when its exit or its stop fires.
"""

from __future__ import annotations

import enum
from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import date, time, timedelta
from decimal import Decimal, InvalidOperation, localcontext
from itertools import product
from types import MappingProxyType
from typing import Any, ClassVar

from desk.lines import LINES
from desk.store import Bar
from desk.strategy import ARITHMETIC, RANGES, Declared, Rule, Timeframe
from lab.block_base import Kind, Param
from lab.block_oscillators import share_rsi
from lab.block_vwap import SESSION
from lab.blocks import BLOCKS

PLACES = tuple(kind.value for kind in Kind)  #: the places that decide
#: One setting of a row, as (place, parameter), and the values to try, lowest first.
Ranges = Mapping[tuple[str, str], tuple[int | Decimal, ...]]
Order = tuple[tuple[tuple[str, str], tuple[str, str]], ...]  #: (low, high) settings, by name
_DAY = date(2020, 1, 1)
MOST_FILTERS = 5  #: a row's filters at most (TRAWL's combinations of 3 to 5)
Placed = tuple[str, Mapping[str, int | Decimal]]  #: a block's name and its checked parameters


class Holding(enum.Enum):
    """How a rule's trade is held, priced by the one rung (`lab.rung.judge`)."""

    NEXT_OPEN = "next_open"  #: decided at a close, bought at the next open, sold by stop or rule
    OVERNIGHT = "overnight"  #: bought at the close, sold at the next open: one night, no stop
    SAME_DAY = "same_day"  #: decided at a close, bought at the next open, sold at that day's close


def _holding(row: Mapping[str, Any]) -> Holding:
    """The holding a row names, next_open when it names none, or refused."""
    named = row.get("holding", Holding.NEXT_OPEN.value)
    known = {h.value: h for h in Holding}
    if not isinstance(named, str) or named not in known:
        raise ValueError(f"spec {row['name']}: holding {named!r} is none of {sorted(known)}")
    return known[named]


ROW_SPANS = {"1d": Timeframe.DAILY, "5m": Timeframe.FIVE_MINUTES}  #: a row's bars


def _bar(row: Mapping[str, Any], blocks: set[str]) -> Timeframe:
    """The bar a row trades on, daily when it names none, or refused: a span unknown, or daily
    for a row naming a block anchored to the session (`block_vwap.SESSION`)."""
    if (named := row.get("span", "1d")) not in ROW_SPANS:
        raise ValueError(f"spec {row['name']}: span {named!r} is none of {sorted(ROW_SPANS)}")
    if ROW_SPANS[named] is Timeframe.DAILY and (session := sorted(blocks & SESSION)):
        raise ValueError(f"spec {row['name']}: {session} read a session, intraday only; span 5m")
    return ROW_SPANS[named]


class Reads(enum.Enum):
    """The bars a rule decides on; the ladder's cell must serve these, never another."""

    OWN = "own"  #: the line's own prices
    RATIO = "ratio"  #: the line's close over its named index line's close
    BREADTH = "breadth"  #: the market's advances over advances plus declines (`ratio_bars`)


def _reads(row: Mapping[str, Any]) -> tuple[Reads, str | None]:
    """The bars a row reads and its index line: a ratio row names one known line, no other
    row names any; anything else is refused."""
    named, index = row.get("reads", Reads.OWN.value), row.get("index")
    known = {r.value: r for r in Reads}
    if not isinstance(named, str) or named not in known:
        raise ValueError(f"spec {row['name']}: reads {named!r} is none of {sorted(known)}")
    if (known[named] is Reads.RATIO) != (index is not None):
        raise ValueError(f"spec {row['name']}: a row reading ratio bars names its index line")
    if index is not None and index not in {line.symbol for line in LINES}:
        raise ValueError(f"spec {row['name']}: index {index!r} is no line of desk.lines")
    return known[named], index


@dataclass(frozen=True)
class Case:
    """A known answer: bars as (high, low, close) or (open, high, low, close, volume), and whether
    the rule wants to be in the market after each, holding what it last wanted."""

    bars: tuple[tuple[Decimal, ...], ...]
    wants: tuple[bool, ...]
    times: tuple[time, ...] = ()


def _number(where: str, param: Param, value: Any) -> int | Decimal:
    """One parameter, of its kind and inside its range, or refused."""
    kind = param.kind
    if isinstance(value, bool) or type(value) not in (int, str, Decimal):
        raise ValueError(f"{where} is {value!r}, not a {kind.__name__}")
    if kind is int and type(value) is not int:
        raise ValueError(f"{where} is {value!r}, not a whole number")
    try:
        made = kind(value)
    except InvalidOperation:
        raise ValueError(f"{where} is {value!r}, not a number") from None
    if not param.low <= made <= param.high:
        raise ValueError(f"{where} is {made}, outside {param.low} to {param.high}")
    return made


def _place(row: Mapping[str, Any], place: str) -> tuple[str, Mapping[str, int | Decimal]]:
    """The block a place names, and its parameters checked against what the block takes."""
    name = row[place]
    spot = BLOCKS.get(name) if isinstance(name, str) else None
    if spot is None:
        raise ValueError(f"{place}: unknown block {name!r}; known: {sorted(BLOCKS)}")
    if spot.kind.value != place:
        raise ValueError(f"{place}: block {name!r} is a {spot.kind.value}, not a {place}")
    given = row["params"].get(place, {})
    if not isinstance(given, Mapping) or set(given) != set(spot.params):
        raise ValueError(f"{place} {name}: takes parameters {sorted(spot.params)}, got {given!r}")
    return name, MappingProxyType(
        {k: _number(f"{place} {name} {k}", p, given[k]) for k, p in spot.params.items()}
    )


def _filters(row: Mapping[str, Any]) -> tuple[Mapping[str, Any], tuple[Placed, ...]]:
    """A row writing `filters` as one writing its first as `filter`, and the rest placed; a
    row writing both, none or more than five, or not one parameter set per filter, is refused."""
    if "filters" not in row:
        return row, ()
    names, params = row["filters"], row["params"]
    if "filter" in row or not isinstance(names, list) or not 1 <= len(names) <= MOST_FILTERS:
        raise ValueError(f"spec {row['name']}: filter or filters, 1 to {MOST_FILTERS} names")
    given = params.get("filters", [{}] * len(names)) if isinstance(params, Mapping) else None
    if not isinstance(given, list) or len(given) != len(names):
        raise ValueError(f"spec {row['name']} filters: params {given!r} are not one for each")
    one = {k: v for k, v in row.items() if k != "filters"} | {"filter": names[0]}
    one["params"] = {k: v for k, v in params.items() if k != "filters"} | {"filter": given[0]}
    rest = (
        _place({"filter": n, "params": {"filter": p}}, "filter")
        for n, p in zip(names[1:], given[1:], strict=True)
    )
    return one, tuple(rest)


def _case(n: int, raw: Any) -> Case:
    if not isinstance(raw, Mapping) or not {"bars", "wants"} <= set(raw) <= {
        "bars",
        "wants",
        "times",
    }:
        raise ValueError(f"case {n}: needs bars and wants, and may name times, got {raw!r}")
    if len(raw["bars"]) != len(raw["wants"]) or any(len(bar) not in (3, 5) for bar in raw["bars"]):
        raise ValueError(
            f"case {n}: bars are [high, low, close] or [open, high, low, close, volume], one wish"
            " for each"
        )
    times = tuple(time.fromisoformat(t) for t in raw.get("times", ()))
    if times and len(times) != len(raw["bars"]):
        raise ValueError(f"case {n}: times are one clock time for each bar, got {len(times)}")
    bars = tuple(tuple(Decimal(str(x)) for x in bar) for bar in raw["bars"])
    return Case(bars, tuple(bool(w) for w in raw["wants"]), times)


def _span(where: str, values: Any) -> Any:
    """A range written { from, to, step } as its values, from up to to by step; any other
    form as written. A step not a whole number above nought, or no values, is refused."""
    if not isinstance(values, Mapping):
        return values
    if set(values) != {"from", "to", "step"}:
        raise ValueError(f"{where}: {dict(values)!r} is no {{ from, to, step }}")
    low, high, step = (values[k] for k in ("from", "to", "step"))
    if any(type(n) is not int for n in (low, high, step)) or step <= 0 or low > high:
        raise ValueError(f"{where}: {dict(values)!r} steps through no whole numbers")
    return list(range(low, high + 1, step))


def _order(row: Mapping[str, Any], ranges: Ranges) -> Order:
    """A row's order rules, each "place.setting < place.setting" over two of its ranges."""
    keys = {f"{place}.{param}": (place, param) for place, param in ranges}
    rules = row.get("order", [])
    if not isinstance(rules, list):
        raise ValueError(f"spec {row['name']} order: {rules!r} is no list of rules")
    made = []
    for rule in rules:
        sides = rule.split(" < ") if isinstance(rule, str) else []
        if len(sides) != 2 or sides[0] == sides[1] or not set(sides) <= set(keys):
            raise ValueError(f"spec {row['name']} order: {rule!r} is no 'a < b' of two ranges")
        made.append((keys[sides[0]], keys[sides[1]]))
    if made and not any(_holds(tuple(made), ranges, s) for s in product(*ranges.values())):
        raise ValueError(f"spec {row['name']} order: {rules} leaves no variant")
    return tuple(made)


def _holds(order: Order, ranges: Ranges, setting: tuple[int | Decimal, ...]) -> bool:
    """Whether a setting of the ranges keeps every order rule, each by its settings' names:
    the first's value below the second's. A rule naming a setting not ranged is refused."""
    at = dict(zip(ranges, setting, strict=True))
    if missed := {key for rule in order for key in rule} - set(at):
        raise ValueError(f"order {order}: {sorted(missed)} not among the ranges tried")
    return all(at[low] < at[high] for low, high in order)


def _ranges(row: Mapping[str, Any], params: Mapping[str, Mapping[str, Any]]) -> Ranges:
    """A row's ranges as ((place, setting), values), each value held to its block; a range
    off the row, of no values, or not rising (lowest first) is refused. Places joined by "+"
    ("entry+exit") range one setting they share, moved together; their own values must agree."""
    made: dict[tuple[str, str], tuple[int | Decimal, ...]] = {}
    seen: set[tuple[str, str]] = set()  # each place's setting ranged once
    given = row.get("ranges", {})
    places = given.items() if isinstance(given, Mapping) else [("ranges", given)]
    for place, settings in places:
        spots = str(place).split("+")
        alone = set(spots) <= set(PLACES) and len(set(spots)) == len(spots)
        if not alone or not isinstance(settings, Mapping) or not settings:
            raise ValueError(f"spec {row['name']} ranges: {place!r} is no place with settings")
        for param, values in settings.items():
            where = f"spec {row['name']} {place} {param}"
            values = _span(where, values)
            if any(param not in params[s] for s in spots) or not isinstance(values, list):
                raise ValueError(f"{where}: {values!r} is no list of values for a setting")
            twice = any((s, param) in seen for s in spots)
            seen.update((s, param) for s in spots)
            if not values or twice or len({params[s][param] for s in spots}) > 1:
                raise ValueError(f"{where}: {values!r} is no list of values for one setting")
            for spot in spots:
                tried = tuple(_number(where, BLOCKS[row[spot]].params[param], v) for v in values)
            if any(low >= high for low, high in zip(tried, tried[1:], strict=False)):
                raise ValueError(f"{where}: {values} is not lowest first, each value once")
            made[(place, param)] = tried
    return MappingProxyType(made)


@dataclass(frozen=True)
class Spec:
    """A strategy as data. Made only by `Spec.parse`."""

    name: str
    entry: str
    exit: str
    stop: str
    filter: str
    params: Mapping[str, Mapping[str, int | Decimal]]
    source: str
    cases: tuple[Case, ...]
    ranges: Ranges  #: the settings `lab.variants` tries; none for a row tried as written
    holding: Holding  #: how the first rung fills it
    order: Order = ()  #: the ranges' order rules; `ordered` says whether a setting keeps them
    filters: tuple[Placed, ...] = ()  #: the filters after `filter`, each of which must hold too
    reads: Reads = Reads.OWN  #: the bars it decides on
    index: str | None = None  #: the index line a ratio row divides by; None for any other
    span: Timeframe = Timeframe.DAILY  #: the bar it trades on, its rule's `declared.bar`
    underlying: str | None = None  #: the one underlying it trades, priced at quoted spreads

    @classmethod
    def parse(cls, row: Mapping[str, Any]) -> Spec:
        """The spec a row describes, or a ValueError naming what is wrong with it."""
        if "size" in row:  # one home for a trade's size (A4, B2): the desk never imports lab/
            raise ValueError(f"spec {row['name']}: a size; the desk's sizer sizes every trade")
        row, filters = _filters(row)
        fields = {"name", "source", "params", "cases", *PLACES}
        extra = (
            set(row)
            - fields
            - {"ranges", "holding", "order", "reads", "index", "span", "underlying"}
        )
        if fields - set(row) or extra:
            raise ValueError(
                f"spec row: missing {sorted(fields - set(row))}, extra {sorted(extra)}"
            )
        name = row["name"]
        if not isinstance(name, str) or not name.strip() or not str(row["source"]).strip():
            raise ValueError(f"spec {name!r}: a name and a source are written")
        if "[" in name:  # `lab.variants` names a variant `row[settings]`: one trial, one name
            raise ValueError(f"spec {name!r}: a bracket is a variant's name, never a row's")
        if not isinstance(row["params"], Mapping) or set(row["params"]) - set(PLACES):
            raise ValueError(f"spec {name}: params are given for the places {PLACES} only")
        if not row["cases"]:
            raise ValueError(f"spec {name}: no known-answer case")
        chosen = {place: _place(row, place) for place in PLACES}
        ranges = _ranges(row, {place: chosen[place][1] for place in PLACES})
        reads, index = _reads(row)
        under = row.get("underlying")
        if under is not None and (not isinstance(under, str) or not under.strip()):
            raise ValueError(f"spec {name}: underlying {under!r} is not a market's name")
        spec = cls(
            name=name,
            underlying=under,
            source=str(row["source"]),
            params=MappingProxyType({place: chosen[place][1] for place in PLACES}),
            cases=tuple(_case(n, raw) for n, raw in enumerate(row["cases"])),
            ranges=ranges,
            holding=_holding(row),
            order=_order(row, ranges),
            filters=filters,
            reads=reads,
            index=index,
            span=_bar(row, {n for n, _ in (*chosen.values(), *filters)}),
            **{place: chosen[place][0] for place in PLACES},
        )
        spec.hold_cases()
        return spec

    def without(self, place: str) -> Spec:
        """The row again with one place made inert (every close buys, no exit, no stop, no
        filter), the rest and their settings as they were, its ranges for that place and its
        known answers gone; a name that is no place is refused."""
        if place not in PLACES:
            raise ValueError(f"spec {self.name}: {place!r} is no place of {PLACES}")
        inert: dict[str, Any] = {
            "entry": "every_close",
            "exit": "no_exit",
            "stop": "no_stop",
            "filter": "no_filter",
        }

        def rekey(
            key: tuple[str, str],
        ) -> tuple[str, str]:  # a shared range stays on its kept places
            return "+".join(s for s in key[0].split("+") if s != place), key[1]

        ranges = MappingProxyType({rekey(k): v for k, v in self.ranges.items() if rekey(k)[0]})
        order = tuple((rekey(a), rekey(b)) for a, b in self.order)
        return replace(
            self,
            name=f"{self.name}-without-{place}",
            params=MappingProxyType({**self.params, place: {}}),
            ranges=ranges,
            order=tuple(r for r in order if set(r) <= set(ranges)),
            cases=(),
            filters=() if place == "filter" else self.filters,
            **{place: inert[place]},
        )

    def ordered(self, setting: tuple[int | Decimal, ...]) -> bool:
        """Whether a setting of the ranges, in their order, keeps the row's order rules."""
        return _holds(self.order, self.ranges, setting)

    def hold_cases(self) -> None:
        """Refuse the spec unless its rule gives each of its own known answers: a case's bars a
        day each, or on five-minute bars one session's."""
        apart = int(self.span is Timeframe.DAILY)
        for n, case in enumerate(self.cases):
            rule, holding, said = SpecRule(self), False, []
            for k, given in enumerate(case.bars):
                whole = given if len(given) == 5 else (given[2], *given, Decimal(1000))
                (opened, high, low, close, volume), day = whole, _DAY + timedelta(k * apart)
                bar = Bar(day, opened, high, low, close, int(volume))
                holding = rule.step(bar, holding)
                said.append(holding)
            if tuple(said) != case.wants:
                raise ValueError(f"spec {self.name}: case {n} gives {said}, not {case.wants}")


class SpecRule:
    """A spec as the desk's Rule: shown a bar, it says whether to be in the market."""

    declared: ClassVar[Declared] = Declared(Timeframe.DAILY, None, LINES, RANGES)

    def __init__(self, spec: Spec) -> None:
        self._entry, self._exit, self._stop, self._filter = (  # by name, never PLACES' order
            BLOCKS[getattr(spec, place)].make(**spec.params[place])
            for place in ("entry", "exit", "stop", "filter")
        )
        self._filters = tuple(BLOCKS[name].make(**params) for name, params in spec.filters)
        share_rsi((self._entry, self._exit, self._stop, self._filter, *self._filters))
        self._arithmetic = localcontext(ARITHMETIC)  #: entered each bar, built once

    def step(self, bar: Bar, holding: bool) -> bool:
        """Shown the next bar after its close: whether to be in the market from here. Every
        block sees every bar, in place order, and nothing is built per bar."""
        with self._arithmetic:
            entry, leave = self._entry.see(bar, holding), self._exit.see(bar, holding)
            leave = self._stop.see(bar, holding) or leave
            allowed = self._filter.see(bar, holding)
            for block in self._filters:
                allowed = block.see(bar, holding) and allowed
        return not leave if holding else entry and allowed and self._stop.ready


def made(spec: Spec) -> type[Rule]:
    """The rule a spec makes with no arguments, declaring the bar it trades on; it is `SpecRule`
    by module and name, so the code key is that of the engine reading rows."""
    declared = Declared(spec.span, None, LINES, RANGES)
    made = {"__init__": lambda self: SpecRule.__init__(self, spec), "declared": declared}
    return type("SpecRule", (SpecRule,), made)


def ratio_bars(counts: Mapping[date, tuple[int, int]]) -> tuple[Bar, ...]:
    """Ratio bars from `lab.universe.breadth`'s (advances, declines) per session: a bar whose
    every price is advances over advances plus declines, the form Zweig's row reads. A session
    with no advance and no decline has no ratio and is left out."""
    bars = []
    for day, (up, down) in sorted(counts.items()):
        if up + down:
            ratio = Decimal(up) / Decimal(up + down)
            bars.append(Bar(day, ratio, ratio, ratio, ratio, up + down))
    return tuple(bars)
