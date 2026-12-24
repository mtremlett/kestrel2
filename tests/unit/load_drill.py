"""load_drill - THE LOAD DRILL OF SIMCITY (root-blocker 237), run by its test alone, moved whole
from desk/simcity.py, where no command asked for it."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import localcontext
from pathlib import Path
from random import Random

from desk import intraday, simcity, simcity_world, strategy
from desk.broker import Pretend, Report
from desk.orders import Order, Sale, Settings
from desk.simcity import Archive, Rates
from desk.simcity_census import Census

AT_REST = "no order is left working at a day's end"  #: the load drill judges it by the next market


@dataclass(frozen=True)
class Drill:
    """What the load drill came to: the zoo rules it asked, the lines it asked them of, the
    orders answered late and each promise broken, by name."""

    rules: tuple[str, ...]
    lines: tuple[str, ...]
    late: int
    broken: tuple[str, ...]


class _Late(simcity_world._Counted):
    """The pretend broker with no drawn fault: each line's first order is answered working and
    fills at the open of that line's next market (Pretend's lagging)."""

    def __init__(self, archive: Archive, rng: Random) -> None:
        super().__init__(archive, rng)
        self._lagging = {line.symbol for line in archive}
        self.late, self.line_of = 0, dict[str, str]()

    def place(self, order: Order | Sale) -> Report:
        self.bought[order.line.symbol] += isinstance(order, Order)
        report = Pretend.place(self, order)
        self.late += order.order_id in self.working()
        self.line_of[order.order_id] = order.line.symbol
        return report


def load_drill(
    root: Path, archive: Archive, room: Settings, rates: Rates, planted: bool = False
) -> Drill:
    """THE LOAD DRILL (root-blocker 237): one world lived under root in which every line's first
    order is answered late. Every daily zoo rule is asked of every line over the world's days; the
    desk's own zoo round sends orders for its zoo lines alone. An order waiting for its line's next
    market is expected; one still resting after it is named.
    planted: the line of the first late order is halted, so that order never fills."""
    life = simcity._Life(root, archive, room, rates, 0, Census(simcity.PATH))
    life.pretend = broker_ = _Late(life.market, life.rng)
    unfilled = _late_world(life, broker_, planted)
    asked = _ask_zoo(life.market)
    simcity._long_only(life)
    broken = [words for words, kept in life.kept.items() if not kept and words != AT_REST]
    rules, lines = ({pair[at] for pair in asked} for at in (0, 1))
    return Drill(tuple(sorted(rules)), tuple(sorted(lines)), broker_.late, (*broken, *unfilled))


def _late_world(life: simcity._Life, late: _Late, planted: bool) -> list[str]:
    """The drill's world lived day by day; each order still resting after its line's next market
    is named."""
    waiting, unfilled = dict[str, str](), list[str]()  #: waiting: order id to its line
    for on in sorted({b.day for bs in life.market.values() for b in bs if b.day > life.began}):
        late.open(on)
        traded = {line.symbol for line, bars in life.market.items() if on in {b.day for b in bars}}
        for order_id in [o for o, symbol in waiting.items() if symbol in traded]:
            del waiting[order_id]
            if order_id in late.working():
                unfilled.append(f"{order_id}: still resting after its line's next market, {on}")
        try:
            life.live(on)
        except ValueError as refusal:  #: the desk's own word that it cannot go on
            return [*unfilled, f"the desk stops on {on}, saying: {refusal}"]
        for order_id in set(late.working()) - waiting.keys():
            waiting[order_id] = late.line_of[order_id]
            if planted:
                late.halt(waiting[order_id])
                planted = False
    return unfilled


def _ask_zoo(market: Archive) -> set[tuple[str, str]]:
    """Every daily zoo rule asked of every line over its days, each pair asked."""
    with localcontext(strategy.ARITHMETIC):
        for name, rule in intraday.ZOO_DAILY.items():
            for line, bars in market.items():
                strategy._run(name, rule(), line.symbol, bars, False, None)
    return {(name, line.symbol) for name in intraday.ZOO_DAILY for line in market}
