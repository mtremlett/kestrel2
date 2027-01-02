"""judge_rung_command - the command rung of the new ladder, and the one home of the command's two
questions of every line: is it one unit, and is its history there on traded prices.
`mend` hands every rung the market with the lines either question refuses left out, and the market
as planted rides beside it, so this rung reads what was taken out from that one place on every
path: the door's board, the final answer and the real prices alike. A strategy's own prices are the
funds' with their dividends added back, and are named so; a jump in them is set against the desk's
record of each fund's confirmed moves, and one it does not explain waits, named, to be checked
(RB-1061). Its column is frozen in `placed()`."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from itertools import pairwise

import numpy as np

from desk.lines import TAG, Line
from desk.store import Bar
from lab import judge_inputs, universe
from lab.judge_holdings import Holdings
from lab.judge_rung import Answer, Placed, Rung
from lab.judge_strategies import ALL_HISTORY, REGISTERED
from lab.universe_parts import BROAD
from lab.worlds import BROKEN, FALSE, HISTORY, MENDED, YEAR, World

OWNED = ("pence", "young", "missing", "adjusted")  #: the markets with a line the command refuses
READER: Callable[..., judge_inputs.Refusal | None] = judge_inputs.refusal  #: the units reader
SAME_CLOSE = Decimal("0.001")  #: how near a close as traded is to the one recorded to be it
TRUE: dict[str, dict[str, float]] = {}  #: a fund's true moves, by day, as last checked at the door
PARTED: dict[str, judge_inputs.Refusal] = {}  #: a fund whose closes as traded and dividends part
PAYOUT = 0.10  #: one day's most a dividend can lift closes with dividends in, against as traded
ROUNDED = 0.005  #: a fall in that ratio is no dividend's: the cents of either series, rounded
TENTH = 0.10  #: a move of a tenth or more, up or down, is asked of whether a true move explains it
FLAT_SESSIONS = 20  #: sessions a price may stand still through (cash alone may stand longer)
FIRST_JUDGED = f"s{YEAR + 1:05d}"  #: a year of sessions before it, though a market lacks its first


@dataclass(frozen=True)
class Mended(World):
    """A market as a rung is handed it, with the market as planted (or as read) beside it."""

    planted: World | None = None


def as_planted(world: World) -> World:
    """The market before the command left any line out: the one a mended market carries, else
    the market itself."""
    return world.planted if isinstance(world, Mended) and world.planted is not None else world


def read_units(world: World) -> judge_inputs.Reading:
    """The command's first question, of every line: is it one unit? A refused line is named with
    its day and both prices, and the other lines go on. A line's own true moves on record, each
    with its size (`World.confirmed`), are read as a real fund's are."""
    days = [f"s{t:05d}" for t in range(world.prices.shape[1])]
    fit: list[str] = []
    left: list[judge_inputs.Left] = []
    for i, closes in enumerate(world.prices):
        on_record = {days[t]: n for line, t, n in world.splits if line == i}
        real = {days[t]: times for line, t, times in world.confirmed if line == i}
        got = READER(days, closes.tolist(), on_record, real)
        if got is None:
            fit.append(f"line-{i}")
        else:
            left.append(judge_inputs.Left(f"line-{i}", str(got)))
    return judge_inputs.Reading(tuple(fit), tuple(left))


def read_histories(
    world: World, wanted: judge_inputs.Basis = judge_inputs.Basis.TRADED
) -> judge_inputs.Reading:
    """The command's second question, of every line: is its history there, on the prices `wanted`,
    those that traded unless told? A line too young, holed or on the other prices is named and
    counted, never a fault; the others go on."""
    held = ~np.isnan(world.prices)
    named = np.array([f"s{t:05d}" for t in range(held.shape[1])], dtype=object)  # named once
    sessions = named[held.any(axis=0)].tolist()
    lines = {
        f"line-{i}": (
            judge_inputs.Basis.ADJUSTED if i in world.adjusted else judge_inputs.Basis.TRADED,
            named[row].tolist(),
        )
        for i, row in enumerate(held)
    }
    return judge_inputs.read_lines(lines, sessions, FIRST_JUDGED, wanted)


def left_out(world: World) -> set[int]:
    """The lines of the market as planted that either question refuses, by their place."""
    planted = as_planted(world)
    left = read_units(planted).left + read_histories(planted).left
    return {int(x.line.split("-")[1]) for x in left}


def mend(world: World) -> Mended:
    """A market, planted or real, as a rung is handed it: the readers' refusals left out, a split
    on record mended in the days before it (so none is left to mend, and no adjusted line left),
    and the market as planted carried beside."""
    out = left_out(world)
    keep = [i for i in range(world.prices.shape[0]) if i not in out]
    prices = world.prices.copy()
    for line, t, n in world.splits:  #: a recorded split mends the days before it
        prices[line, :t] /= n
    kept = replace(world, returns=world.returns[keep], prices=prices[keep], splits=(), adjusted=())
    kept = replace(kept, confirmed=())  #: read of the market as planted, by its own places
    fields = {k: getattr(kept, k) for k in World.__dataclass_fields__}
    return Mended(**fields, planted=as_planted(world))


def commands(world: World, marks: dict[str, float]) -> bool:
    """Passes only when no more lines of the market as planted than the mark are refused by the
    command's two questions, however mended the market it is handed."""
    return len(left_out(world)) <= marks["refused"]


def funds_of(name: str) -> tuple[str, ...]:
    """The funds of a strategy's grid, a line each, in its order: a faithful card's own, SPY first
    and cash last, else the board's ten."""
    from lab import card_board, card_rows  #: a real strategy's alone: a planted proof reads no card

    card = name.removesuffix(ALL_HISTORY)
    if card not in card_board.names():
        return tuple(us for us, _ in BROAD.values())
    asked = card_rows.one(card, card_rows.CARDS).lines
    ends = (card_board.MARKET, card_board.CASH)
    return (ends[0], *(fund for fund in asked if fund not in ends), ends[1])


def read_by(
    card: str, door: Callable[[Line], Sequence[Bar]]
) -> dict[str, tuple[tuple[date, ...], list[float]]]:
    """The prices a faithful card decides on, held or only read, by fund: with dividends added back
    or as traded, as its row says, from their first day; and the true moves of all its funds are
    checked at the `door`. A reference series is no fund: left out."""
    from lab import card_board, card_rows  #: as in `funds_of`

    row, out = card_rows.one(card, card_rows.CARDS), {}
    whole = row.says["prices"] == "with_dividends"
    for fund in (f for f in row.reads if f not in card_board._published()):
        bars = card_board._bars(door, fund, whole)
        pence = [float(bar.close * 100) for bar in bars]
        out[fund + TAG * whole] = (tuple(bar.day for bar in bars), pence)
    funds = {*funds_of(card), *(fund.removesuffix(TAG) for fund in out)}
    check(door, [card_board._listed(fund) for fund in sorted(funds)])
    return out


def _traded(door: Callable[[Line], Sequence[Bar]], line: Line) -> Sequence[Bar]:
    """A fund's bars as traded from the door: none when the store never held it so (`Whole`)."""
    asked: Callable[[Line], Sequence[Bar]] = getattr(door, "traded", door)
    try:
        return asked(line)
    except (ValueError, KeyError):  #: a door's word for a fund it lacks: no move of it is checked
        return ()


def _us_line(symbol: str) -> Line | None:
    """The desk's New York line for a fund, or None when the list lacks it."""
    return next((ln for ln in universe.UNIVERSE if ln.venue == "US" and ln.symbol == symbol), None)


def _broad_moves(door: Callable[[Line], Sequence[Bar]]) -> dict[str, dict[date, float]]:
    """Each of the ten broad funds' moves as traded, by day, for those the door holds."""
    moves: dict[str, dict[date, float]] = {}
    for us, _ in BROAD.values():
        line = _us_line(us)
        if line is not None:
            bars = _traded(door, line)
            moves[us] = {on.day: float(on.close / before.close) for before, on in pairwise(bars)}
    return moves


def _went_with(move: float, others: Sequence[float]) -> bool:
    """Whether another broad fund went the same way that day by a third as much as this or more:
    the one way a true fall is told of, where the desk's record holds none of it (RB-1270)."""
    return any(
        (other - 1) * (move - 1) > 0 and abs(other - 1) >= abs(move - 1) / 3 for other in others
    )


def _apart(traded: Sequence[Bar], whole: Sequence[Bar]) -> judge_inputs.Refusal | None:
    """The first day the closes with dividends in part from the closes as traded by more than a
    dividend can: the ratio between them only rises, and by a payout at most, on an ex-day."""
    with_dividends = {bar.day: bar for bar in whole}
    last: tuple[date, float] | None = None
    for bar in traded:
        if (both := with_dividends.get(bar.day)) is None:
            continue
        ratio = float(both.close / bar.close)
        if last is not None and not last[1] * (1 - ROUNDED) <= ratio <= last[1] * (1 + PAYOUT):
            why = "closes as traded and with dividends part by more than a payout can explain"
            return judge_inputs.Refusal(str(bar.day), float(bar.close), float(both.close), why)
        last = (bar.day, ratio)
    return None


def confirmed(fund: str) -> dict[date, Decimal]:
    """The desk's own record of a fund's true moves, never a split: each day, and the close as
    traded it was recorded at."""
    lines = (ln for ln in universe.UNIVERSE if ln.venue == "US" and ln.symbol == fund)
    return {day: close for line in lines for day, close in line.real_moves}


@dataclass(frozen=True)
class Whole:
    """A board's funds, already read whole with dividends in, as a door; the plain ones, as traded,
    are its own door's, so the record of true moves is checked. A door that has none to give checks
    none: a recorded day is then asked about, never let through."""

    held: Mapping[str, Sequence[Bar]]
    door: Callable[[Line], Sequence[Bar]]

    def __call__(self, line: Line) -> Sequence[Bar]:
        return self.held[line.symbol]

    def traded(self, line: Line) -> Sequence[Bar]:
        """The fund's bars as traded, from the board's own door."""
        asked: Callable[[Line], Sequence[Bar]] | None = getattr(self.door, "traded", None)
        try:
            return asked(line) if asked else ()
        except ValueError:  #: the store never held it as traded: no move of it is checked
            return ()


def check(door: Callable[[Line], Sequence[Bar]], lines: Sequence[Line]) -> None:
    """THE ONE DOOR to the funds' true moves (`TRUE`) and to prices that part (`PARTED`).
    The record is of closes as traded, and a strategy is judged on closes with dividends added
    back: so a recorded day counts only where the fund's own close as traded is the one recorded,
    and it frees only a move of that day's size. A move another broad fund made the same way, by a
    third as much or more, is a true move too, with no record of it needed."""
    broad = _broad_moves(door)
    for line in lines:
        fund = replace(line, symbol=line.symbol.removesuffix(TAG), adjusted=False)
        record, moves = confirmed(fund.symbol), dict[str, float]()
        traded = _traded(door, fund)
        others = [m for sym, m in broad.items() if sym != fund.symbol]
        for before, on in pairwise(traded):
            move = float(on.close / before.close)
            if (
                on.day in record
                and abs(on.close / record[on.day] - 1) <= SAME_CLOSE
                or _went_with(move, [m[on.day] for m in others if on.day in m])
            ):
                moves[str(on.day)] = move
        TRUE[fund.symbol] = moves
        PARTED.pop(fund.symbol, None)
        try:
            whole = door(replace(fund, symbol=fund.symbol + TAG))
        except (ValueError, KeyError):  #: no dividends series held: nothing to part
            whole = ()
        if traded and whole and (apart := _apart(traded, whole)):
            PARTED[fund.symbol] = apart


def jump(
    fund: str, days: Sequence[object], pence: Sequence[float], units_alone: bool = False
) -> judge_inputs.Refusal | None:
    """The first jump in a fund's closes that no record explains, or None: asked by a strategy's
    ticket (`judge_ticket.doubt`) and its death lines, where a fall is never held back to be
    checked; `units_alone`, by the board of its lines, of a move no market makes."""
    return READER([str(day) for day in days], pence, {}, TRUE.get(fund, {}), units_alone)


def doubt(fund: str, days: Sequence[object], pence: Sequence[float]) -> judge_inputs.Refusal | None:
    """The first price in a fund's closes that gives a verdict nothing to stand on, or None: the
    units reader's jump, then `unexplained`, asked by this rung alone (RB-1270)."""
    from lab import card_board  #: as in `funds_of`: the cash fund's name is the desk's own

    if got := jump(fund, days, pence):
        return got
    cash = fund.removesuffix(TAG) == card_board.CASH
    return unexplained([str(day) for day in days], pence, TRUE.get(fund, {}), cash)


def unexplained(
    days: Sequence[str], closes: Sequence[float], real: Mapping[str, float], cash: bool
) -> judge_inputs.Refusal | None:
    """The first move of a tenth or more that no true move on record explains, or the first run of
    `FLAT_SESSIONS` sessions without a move (cash aside), whichever is first, or None (RB-1270)."""
    price = np.asarray(closes, dtype=np.float64)
    with np.errstate(divide="ignore", invalid="ignore"):
        moves = price[1:] / price[:-1]
    moved: tuple[int, judge_inputs.Refusal] | None = None
    for k in np.flatnonzero((moves <= 1 - TENTH) | (moves >= 1 + TENTH)):
        day, move = days[k + 1], float(moves[k])
        true = real.get(day)
        if true is not None and abs(move / true - 1) <= judge_inputs.WITHIN:
            continue
        why = f"a move of {move:g} times nobody explains: it waits to be checked"
        moved = (k + 1, judge_inputs.Refusal(day, closes[k], closes[k + 1], why))
        break
    still = None if cash else _still(closes)
    if still is not None and (moved is None or still < moved[0]):
        why = f"{FLAT_SESSIONS} sessions without a move: it waits to be checked"
        return judge_inputs.Refusal(days[still], closes[still - 1], closes[still], why)
    return moved[1] if moved is not None else None


def _still(closes: Sequence[float]) -> int | None:
    """The session that ends a run of `FLAT_SESSIONS` sessions without a move, or None."""
    run = 0
    for k in range(1, len(closes)):
        run = run + 1 if closes[k] == closes[k - 1] else 0
        if run >= FLAT_SESSIONS:
            return k
    return None


def refused(h: Holdings) -> tuple[judge_inputs.Left, ...]:
    """Each fund of a strategy's own grid that either question refuses, by its name and why; its
    prices are read as what they are, with dividends added back and every split mended. A jump is
    asked of the whole history it is held for, as a fall is, and of every price it was decided on,
    of a fund it only reads too (`read_by`); the sessions, of its judged years."""
    funds, whole = funds_of(h.name), h.whole
    prices = np.where(h.closes > 0, h.closes, np.nan).T.astype(np.float64)
    named = funds if len(funds) == len(prices) else tuple(f"line-{i}" for i in range(len(prices)))
    left = []
    lived = np.where(whole.closes > 0, whole.closes, np.nan).T.astype(np.float64)
    for fund, closes in zip(named, lived, strict=True):
        got = doubt(fund, whole.days or range(len(closes)), closes.tolist()) or PARTED.get(fund)
        if got:
            left.append(judge_inputs.Left(fund + TAG, str(got)))
    rule, held = REGISTERED.get(h.name), {x.line for x in left}
    for fund, (days, pence) in (rule.read if rule else {}).items():
        plain = fund.removesuffix(TAG)
        got = None if fund in held else doubt(plain, days, pence) or PARTED.get(plain)
        left += [judge_inputs.Left(fund, str(got))] if got else []
    blank = np.zeros_like(prices)
    every = tuple(range(len(prices)))
    world = World(returns=blank, swing=blank[0], falls=(), prices=prices, adjusted=every)
    jumped = {x.line for x in left}
    for one in read_histories(world, judge_inputs.Basis.ADJUSTED).left:
        fund = named[int(one.line.split("-")[1])] + TAG
        left += [] if fund in jumped else [replace(one, line=fund)]
    return tuple(left)


def told(h: Holdings) -> str:
    """The command's refusals of a strategy's funds, each named with its day and why, for the
    row's words; none when it refuses nothing."""
    left = refused(h)
    return "; told: " + "; ".join(f"{x.line} {x.why}" for x in left) if left else ""


def holdings(h: Holdings, marks: dict[str, float]) -> bool:
    """This rung asked of a strategy's closes: a close of nothing is a session the line lacks."""
    return len(refused(h)) <= marks["refused"]


COMMAND = Rung("command", (("refused", 0.0),), commands)


def placed() -> Placed:
    """This rung, its place (last: it reads lines, not a book), its frozen answers on every planted
    market (its own four refused, the rest passed, on five seeds of five) and the markets it
    owns."""
    worlds = ("edge-1.0", "edge-0.7", "edge-0.4", "none", "ride", *BROKEN, *HISTORY, *MENDED)
    answers = {w: Answer(w not in OWNED, 1.0, 5) for w in (*worlds, *FALSE)}
    return Placed(8, COMMAND, answers, {w: "command" for w in OWNED})
