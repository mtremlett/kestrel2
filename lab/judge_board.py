"""judge_board - A STRATEGY'S SETTINGS AND MARKS, DATED BEFORE IT IS FIRST JUDGED, AND ITS ROW.

The board's prices are read through the ladder's one price door (`history_bars.reader`), nowhere
else, and each row carries the day it was judged. Each strategy files its settings and every
rung's marks with the day written; a file dated on or after the strategy's first run, or none, is
refused by name, so a setting changed after a run cannot go unseen."""

from __future__ import annotations

import hashlib
import importlib
import inspect
import os
import pkgutil
import sys
import tempfile
import threading
from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from functools import cache, partial
from pathlib import Path
from types import ModuleType
from typing import NamedTuple

import numpy as np
from numpy.typing import NDArray

from desk import venues
from desk.lines import TAG, Line
from desk.store import Bar
from lab import (
    card_board,
    card_freeze,
    cell,
    history_bars,
    judge,
    judge_bench,
    judge_board_crash,
    judge_book,
    judge_catalogue,
    judge_catalogue_tries,
    judge_costs,
    judge_counted,
    judge_final,
    judge_luck,
    judge_results,
    judge_rung,
    judge_strategies,
    judge_tries,
    ladder_epon,
    search_door,
    universe,
)
from lab.judge_book import FULL
from lab.judge_holdings import AT_MONTH_ENDS_TAIL, Holdings
from lab.judge_kept import Store
from lab.judge_strategies import THE_FOUR
from lab.universe_parts import BROAD
from lab.worlds import YEAR, World

FILED = date(2026, 12, 13)  #: the day the settings and marks were filed, as on main


class Filed(NamedTuple):
    """One strategy's file: its settings and each rung's marks, with the day they were written."""

    strategy: str
    written: date
    settings: tuple[tuple[str, float], ...]
    marks: tuple[tuple[str, tuple[tuple[str, float], ...]], ...]  #: rung -> its marks


class Refused(ValueError):
    """A strategy whose file is missing, or dated no earlier than its first run."""


def accept(files: dict[str, Filed], first_runs: dict[str, date]) -> dict[str, Filed]:
    """The files of every strategy that has run, each dated before its first run, else refused."""
    for name, ran in sorted(first_runs.items()):
        filed = files.get(name)
        if filed is None:
            raise Refused(f"{name}: no settings or marks on file before its first run, {ran}")
        if filed.written >= ran:
            raise Refused(f"{name}: file dated {filed.written}, not before its first run, {ran}")
    return files


class Cell(NamedTuple):
    """One rung's answer for one strategy, with the day it was judged."""

    answer: bool
    judged: date


Kept = dict[str, dict[str, Cell]]  #: strategy -> rung -> its answer, kept from run to run


HUNG_AFTER = 600.0  #: the time one strategy has to answer every rung


class Hung(Exception):
    """A strategy that did not answer inside its time."""


def _within(column: Callable[[], dict[str, Cell]], limit: float) -> dict[str, Cell]:
    """One strategy's whole column, given `limit` seconds; one that runs past it raises `Hung`, its
    worker left behind as a daemon, never waited for. A fault in the worker reaches the caller."""
    got: list[dict[str, Cell]] = []
    failed: list[BaseException] = []

    def work() -> None:
        try:
            got.append(column())
        finally:  # a fault still ends the worker loudly, and is handed to the caller as well
            if (fault := sys.exc_info()[1]) is not None:
                failed.append(fault)

    worker = threading.Thread(target=work, daemon=True)
    worker.start()
    worker.join(limit)
    if failed:
        raise failed[0]
    if not got:
        raise Hung(f"not answered in {limit:g}s")
    return got[0]


def extend(
    kept: Kept,
    up: tuple[judge.Rung, ...],
    ask: Callable[[str, judge.Rung], bool],
    judged: date,
    limit: float = HUNG_AFTER,
    names: Iterable[str] | None = None,
) -> Kept:
    """The kept board with a column for each standing rung it lacks, asked now and dated `judged`;
    a column already kept is never asked again, its answer and day unchanged. A strategy that
    runs past `limit` over all its rungs is stopped and left out, the others as they would be
    without it."""
    board: Kept = {}

    def column(name: str) -> dict[str, Cell]:
        return {r.name: kept.get(name, {}).get(r.name) or Cell(ask(name, r), judged) for r in up}

    for name in THE_FOUR if names is None else names:
        try:
            board[name] = _within(partial(column, name), limit)
        except Hung:
            continue
    return board


def real_world(door: Callable[[Line], Sequence[Bar]], lines: Sequence[Line]) -> World:
    """The lines' closes, each read once through the price door, as a market a rung is judged on:
    a session a line lacks is left empty, never filled."""
    bars = [{b.day: float(b.close) for b in door(line)} for line in lines]
    sessions = sorted(set().union(*bars))
    prices = np.array([[held.get(day, np.nan) for day in sessions] for held in bars])
    moves = np.diff(np.log(prices), axis=1, prepend=np.log(prices[:, :1]))
    return World(moves, np.full(len(sessions), np.nanstd(moves)), (), prices)


def askable() -> tuple[str, ...]:
    """Every name the board can be asked, each once: the four, then the rules of EPON's own plan the
    funds can feed, then every other such rule of the catalogue, by name."""
    fed = judge_catalogue.fed()
    epon = (name for name in ladder_epon.eponymous() if name in fed)
    month_ends = (f"{name}{AT_MONTH_ENDS_TAIL}" for name in THE_FOUR)
    return tuple(dict.fromkeys((*THE_FOUR, *month_ends, *epon, *fed)))


def rules() -> tuple[str, ...]:
    """The names askable that are rules, not a form of one of the four at its month ends."""
    return tuple(n for n in askable() if not n.endswith(AT_MONTH_ENDS_TAIL))


def _is_rule(only: str | None) -> bool:
    """Whether one name is asked and it is a catalogue rule's, not one of the four's."""
    return only is not None and only.removesuffix(AT_MONTH_ENDS_TAIL) not in THE_FOUR


def _catalogue(
    only: str | None,
    funds: Sequence[Sequence[Bar]],
    closes: NDArray[np.int64],
    days: tuple[date, ...],
) -> str | None:
    """A catalogue rule asked by name (RB-351): its decisions on the funds' bars are set where
    `held` reads them, a rule of the frozen list's (`search_door`) made with the sessions' days; a
    rule the funds cannot feed is named and skipped, with its reason."""
    if only is None or not _is_rule(only):
        return None
    try:
        if only in search_door.names():
            made = search_door.decided(only, closes, days)
        else:
            made = judge_catalogue.decided(only, funds)
        judge_strategies.register(only, closes, made)
    except judge_catalogue.Unfed as why:
        return f"{only}: skipped, {why}"
    return None


def _tried_with(only: str | None, tries: Iterable[judge_tries.Try]) -> Iterable[judge_tries.Try]:
    """The tries a luck mark counts: a catalogue rule's mark counts every rule and setting ever
    tried, never only the four's; the four at their month ends are tries too, each a second
    backtest of its strategy, counted whatever is asked: the whole board, a daily form or its
    month-end one."""
    month_ends = [f"{name}{AT_MONTH_ENDS_TAIL}" for name in THE_FOUR]
    if not _is_rule(only):
        return (*tries, *(judge_tries.Try(n, ()) for n in month_ends))
    return (*tries, *judge_catalogue_tries.tried([str(only), *month_ends]))


def _whole(read: dict[str, list[Bar]], lines: Sequence[Line]) -> NDArray[np.int64]:
    """The lines' closes in whole pence, a session a row, once the command has read them: a line it
    leaves out, or one lacking a session, is refused."""
    world = judge.mend(real_world(lambda ln: read[ln.symbol], lines))
    if world.prices.shape[0] != len(lines) or np.isnan(world.prices).any():
        raise ValueError(f"the board needs all {len(lines)} lines whole on one set of sessions")
    return np.asarray(np.round(world.prices.T * 100), dtype=np.int64)


def rows(
    door: Callable[[Line], Sequence[Bar]],
    lines: Sequence[Line],
    judged: date,
    tries: Iterable[judge_tries.Try] = (),
    store: Store | None = None,
    limit: float = HUNG_AFTER,
    only: str | None = None,
    keep: Path | None = None,
) -> tuple[str, ...]:
    """Each strategy's row on the real prices: every rung that stands, its answer, the final
    judge's one answer (`answered`) and the day. With `only`, that one strategy's row alone (no
    other's holdings read), then the holding row. With a `store`, an answer already kept under all
    that made it is not asked again; with `keep`, each final answer is kept under that data folder
    by its one writer (`judge_final.record`), a "not yet" never.

    `lines` are the ten kinds' lines, cash last; one left out, or lacking a session, is refused."""
    _ladder_whole()
    read = {ln.symbol: list(door(ln)) for ln in lines}  #: each line read once
    store = None if _is_rule(only) else store  #: a rule's code and bars are in no kept key
    closes = _whole(read, lines)
    days = tuple(sorted(set().union(*({b.day for b in got} for got in read.values()))))
    if skipped := _catalogue(only, [read[ln.symbol] for ln in lines], closes, days):
        return (skipped,)
    names = tuple(THE_FOUR) if only is None else (only,)
    return _rows(names, closes, days, judged, tries, store, limit, keep)


def _rows(
    names: tuple[str, ...],
    closes: NDArray[np.int64],
    days: tuple[date, ...],
    judged: date,
    tries: Iterable[judge_tries.Try],
    store: Store | None = None,
    limit: float = HUNG_AFTER,
    keep: Path | None = None,
    said: str = "",
) -> tuple[str, ...]:
    """The named strategies' rows on closes and days already whole, then the holding row; `said`
    is a card's own words, put before its final answer."""
    mark = judge_tries.mark(max(1, judge_tries.count(tries)))  #: never under the rung's 3.16
    proved = _up() if store is None else _proved(store)
    up = _marked(proved, mark)
    ask = partial(_asked, closes=closes, days=days)
    kept = extend(
        {}, up, ask if store is None else remembered(store, closes, days, ask), judged, limit, names
    )
    told = _told(up, kept, closes, days, keep, judged)
    return (
        *(
            f"{name}: hung, stopped after {limit:g}s and given no answer"
            if name not in kept
            else _cells(name, up, kept[name])
            + _costed(name, closes, days)
            + _luck_figure(name, closes, days, mark)
            + _untested(Holdings(name, closes, days).whole)
            + said
            + told[name]
            + f"; judged {judged}"
            for name in names
        ),
        _holding(closes) + f"; judged {judged}",
    )


def _costed(name: str, closes: NDArray[np.int64], days: tuple[date, ...]) -> str:
    """One strategy's cost figures, on the holdings it makes on its own days."""
    h = Holdings(name, closes, days)
    read = judge_costs.read(closes, h.held(), judge.CAPITAL, judge_book.Costs(), how=h.how)
    return _figures(read, len(closes))


def _rung_files() -> dict[str, ModuleType]:
    """Every rung's own file by its rung's name: each `lab/judge_rung_<name>.py`, found, never
    named."""
    found = (n for _, n, _ in pkgutil.iter_modules([str(Path(__file__).parent)]))
    rungs = sorted(n for n in found if n.startswith("judge_rung_"))
    files = (importlib.import_module(f"lab.{n}") for n in rungs)
    return {f.__name__.removeprefix("lab.judge_rung_"): f for f in files}


EVERY_FILE = _rung_files()
#: those the board can ask of a strategy's holdings
RUNG_FILES = {name: file for name, file in EVERY_FILE.items() if hasattr(file, "holdings")}
BOARD_RUNGS: tuple[judge.Rung, ...] = (
    *judge.WRITTEN,
    judge_board_crash.BOARD_CRASH,
)


PROOFS = Path(
    tempfile.gettempdir(), "kestrel2_rung_proofs"
)  #: keyed by code hash, so shared safely


@cache
def _up() -> tuple[judge.Rung, ...]:
    """The rungs the board asks whose planted answers are all right, each proof kept on disk
    in `PROOFS` under the hash of all that made it, so a new process proves none again."""
    return _proved(Store(PROOFS))


def _stands(rung: judge.Rung) -> bool:
    """Whether a rung's planted answers are all right."""
    if rung.name == "crash":
        return judge_board_crash.proved(rung.marks)
    return bool(judge.standing((rung,), judge.DOOR_COLUMNS))


def _proved(store: Store) -> tuple[judge.Rung, ...]:
    """`_up`, each rung's proof kept in the store under all that made it, so a new start asks the
    planted markets only of a rung whose code, column or market makers changed."""

    def stands(rung: judge.Rung) -> bool:
        makers = (rung.judge.__module__, "lab.worlds", "lab.judge_inputs")
        files = (*judge_counted.sources(makers), Path(judge.__file__))
        parts = {
            "proof": rung.name,
            "code": _code_digest(rung.name),
            "planted": _digest("".join(map(_source_text, files))),
            "column": repr((rung.marks, rung.asked, judge.DOOR_COLUMNS.get(rung.name))),
            "owners": repr(sorted((w, judge.OWNER.get(w)) for w in rung.asked or judge.PLANTED)),
            "numpy": np.__version__,
        }

        def make() -> bytes:
            return b"1" if _stands(rung) else b"0"

        return store.keep(parts, make).data == b"1"

    return tuple(r for r in BOARD_RUNGS if stands(r))


def _source_text(source: Path) -> str:
    """One source file's text."""
    return source.read_text(encoding="utf-8")  # bounded: one source file


def unasked(landed: Iterable[str], asked: Iterable[str]) -> tuple[str, ...]:
    """The rungs whose planted proof has landed and that the board does not ask of strategies.

    A rung not yet built is in neither list: it reads as still to come, never as a fault."""
    return tuple(sorted(set(landed) - set(asked)))


def refuse_unasked(landed: Iterable[str], asked: Iterable[str]) -> None:
    """Turn the board red, by name, when a landed rung is left out of what it asks."""
    left = unasked(landed, asked)
    if left:
        raise Refused(f"the board does not ask the landed rungs: {', '.join(left)}")


def _ladder_whole() -> None:
    """Refuse to judge, by name, while a rung whose file is in `lab/` is not among those asked."""
    landed = (m.__name__.removeprefix("lab.judge_rung_") for m in judge_rung.modules())
    refuse_unasked(landed, (r.name for r in BOARD_RUNGS))


def _holding(closes: NDArray[np.int64]) -> str:
    """Simply holding US shares, the first kind, bought at the second close (the strategies' first
    day) and kept, after the same costs: its yearly gain compounded and its worst fall."""
    weights = np.full(closes.shape, 0, dtype=np.int64)
    weights[1:, 0] = FULL
    costs, days = judge_book.Costs(), len(closes)
    read = judge_costs.read(closes, weights, judge.CAPITAL, costs)
    equity = np.array(judge_book.run(closes, weights, judge.CAPITAL, costs).equity, dtype=float)
    fall = float((1 - equity / np.maximum.accumulate(equity)).max())
    return f"holding US shares: compounded {compounded(read, days):.2%}, worst fall {fall:.2%}"


def _figures(read: judge_costs.Read, days: int) -> str:
    """A row's money: the yearly gain after costs, compounded over the days, with every cost
    doubled, and how many times the costs could rise before the gain is gone."""
    year = YEAR / judge.CAPITAL
    return (
        f"; yearly gain {read.gain * year:.2%}, compounded {compounded(read, days):.2%},"
        f" doubled costs {read.doubled * year:.2%},"
        f" costs could rise {read.times:.1f} times"
    )


FILED_SETTINGS = (  #: as written down on `FILED`: sessions of look-back, as plain figures
    ("blend 21", 21.0),
    ("blend 63", 63.0),
    ("blend 252", 252.0),
    ("dual", 252.0),
    ("average", 210.0),
    ("rank 63", 63.0),
    ("rank 126", 126.0),
    ("rank 252", 252.0),
)
#: each rung's marks as written down on `FILED`; years, survival and stress as frozen when they
#: landed (#5484 14 Dec, #5618 15 Dec, 20 Dec; span 20 Dec), filed when the door came to ask them;
#: the market's as frozen on its own strategy markets, filed 21 Dec
FILED_MARKS: tuple[tuple[str, tuple[tuple[str, float], ...]], ...] = (
    ("span", (("lacked", 0.0),)),
    ("costs", (("floor", 0.0),)),
    ("luck", (("mark", 3.16),)),
    ("years", (("floor", 0.0), ("worst", -2.0))),
    ("survival", (("limit", 0.15),)),
    ("stress", (("most", 0.65),)),
    ("alive", (("sessions", 252.0),)),
    ("walk", (("mark", 3.16),)),
    ("command", (("refused", 0.0),)),
    ("chance", (("beaten", 0.99),)),
    ("market", (("left", 2.0),)),
)


def filed() -> dict[str, Filed]:
    """Each strategy's settings and rungs' marks as written on `FILED`, not read from the code."""
    return {name: Filed(name, FILED, FILED_SETTINGS, FILED_MARKS) for name in THE_FOUR}


def live() -> dict[str, Filed]:
    """Each strategy's settings and the rungs' marks as they stand in the code now."""
    ss = judge_strategies
    settings = (
        *((f"blend {lag}", float(lag)) for lag in ss.BLEND),
        ("dual", float(ss.DUAL)),
        ("average", float(ss.AVERAGE)),
        *((f"rank {lag}", float(lag)) for lag in ss.RANK),
    )
    marks = tuple((r.name, r.marks) for r in judge.WRITTEN)
    return {name: Filed(name, FILED, settings, marks) for name in THE_FOUR}


def _items(file: Filed) -> Counter[tuple[str, float]]:
    """Every setting, rung and mark of a file, each counted, so a repeat or an added rung shows."""
    out = [(f"setting {k}", v) for k, v in file.settings]
    for rung, marks in file.marks:
        out.append((f"rung {rung}", 0.0))
        out += [(f"{rung} mark {k}", v) for k, v in marks]
    return Counter(out)


def agree(files: dict[str, Filed], now: dict[str, Filed]) -> None:
    """Refused, naming the strategy and setting or mark, where the code differs from its file."""
    for name, was in files.items():
        asked, got = _items(was), _items(now[name])
        for key in sorted({k for k, _ in (asked - got) | (got - asked)}):
            filed_v = next((v for k, v in sorted(asked.elements()) if k == key), None)
            now_v = next((v for k, v in sorted(got.elements()) if k == key), None)
            raise Refused(f"{name}: {key} is {now_v}, filed {filed_v}")


def compounded(read: judge_costs.Read, days: int) -> float:
    """The yearly growth that, kept up over `days` sessions, turns the capital into what the mean
    daily gain made of it."""
    return float((1 + read.gain * days / judge.CAPITAL) ** (YEAR / days) - 1)


def funds() -> tuple[Line, ...]:
    """The ten broad kinds' United States funds, cash last; a fund the lists lack is refused."""
    listed = {ln.symbol: ln for ln in universe.UNIVERSE if ln.venue == "US"}
    missing = [f"{kind} ({us})" for kind, (us, _) in BROAD.items() if us not in listed]
    if missing:
        raise Refused(f"no fund listed for {', '.join(missing)}")
    return tuple(listed[us] for us, _ in BROAD.values())


def _known(only: str | None) -> bool:
    """Whether the name asked is a faithful card's row; one that is nothing the desk has is refused
    by name."""
    card = only in card_board.names()
    if only is None or card or not _is_rule(only) or only in search_door.names():
        return card
    if judge_catalogue.refusal(only) == judge_catalogue.Lacks.UNKNOWN.value:
        raise Refused(
            f"{only}: no such strategy or catalogue rule, the list has {', '.join(THE_FOUR)}"
        )
    return False


def command(
    door: Callable[[Line], Sequence[Bar]],
    judged: date,
    lines: Sequence[Line] | None = None,
    tries: Iterable[judge_tries.Try] = (),
    store: Store | None = None,
    only: str | None = None,
    keep: Path | None = None,
) -> tuple[str, ...]:
    """With `only`, that strategy's row alone (a name the list lacks is refused by name), else the
    four strategies' rows, then simply holding US shares, on the funds' prices with their
    dividends in (each fund's `TAG` twin, never the price as traded), from the last fund's first
    day. Refused by name, with no row, when a file is not dated before `judged`, a fund's twin is
    not held, or a fund lacks a session another has. With `keep`, each final answer is kept
    there (`rows`)."""
    card = _known(only)
    tries = _tried_with(only, tries)
    _ladder_whole()  #: `rows` asks only after the prices
    agree(filed(), live())
    accept(filed(), {name: judged for name in THE_FOUR})
    if card:
        return _card(str(only), door, judged, tries, keep)
    lines = tuple(replace(ln, symbol=ln.symbol + TAG) for ln in lines or funds())  #: with dividends
    held_: dict[str, list[Bar]] = {}
    for ln in lines:
        try:
            held_[ln.symbol] = list(door(ln))
        except ValueError as why:  #: the door's own refusal of a fund it does not hold
            raise Refused(f"not held: {ln.symbol}: {why}") from why
    empty = [s for s, b in held_.items() if not b]
    if empty:
        raise Refused(f"not held: {', '.join(empty)}")
    start = max(b[0].day for b in held_.values())
    whole = {s: [b for b in got if b.day >= start] for s, got in held_.items()}
    sessions = set().union(*({b.day for b in got} for got in whole.values()))
    for symbol, got in whole.items():
        lacks = sorted(sessions - {b.day for b in got})
        if lacks:
            raise Refused(f"{symbol}: lacks {len(lacks)} sessions, the first {lacks[0]}")
    month_end = only is not None and only.endswith(AT_MONTH_ENDS_TAIL)
    try:
        board = rows(lambda ln: whole[ln.symbol], lines, judged, tries, store, only=only, keep=keep)
        return (*board, f"{only}: {NOT_KEPT}") if month_end else board
    except ValueError as why:  #: a fund the readers leave out, or too short a history
        raise Refused(str(why)) from why


def _card(
    name: str,
    door: Callable[[Line], Sequence[Bar]],
    judged: date,
    tries: Iterable[judge_tries.Try],
    keep: Path | None,
) -> tuple[str, ...]:
    """A faithful card's row judged on its own funds, years, prices and fill, by the same rungs as
    any other; one not confirmed, not frozen or not held for its years is one line saying so."""
    if why := card_board.gate(name):
        return (f"{name}: {why}",)
    try:
        fed = card_board.read(name, door)
    except card_board.Waits as lacks:
        return (f"{name}: {lacks}",)
    fed.register(name)
    try:
        return _rows((name,), fed.closes, fed.days, judged, tries, keep=keep, said=fed.said)
    except ValueError as why:  #: too short a history for a rung
        raise Refused(str(why)) from why


HOLDINGS_CODE = ("lab.judge_holdings",)


def _code_digest(rung: str) -> str:
    """A digest of the source of every `lab` module one rung's answer is made by, by import: an
    edit to another rung's module leaves it as it was."""
    code = ("lab.judge_board_crash",) if rung == "crash" else (f"lab.judge_rung_{rung}",)
    if rung not in _BY_CLOSES and rung not in RUNG_FILES:
        raise KeyError(f"{rung}: no file of the rung's own to ask")
    files = judge_counted.sources((*HOLDINGS_CODE, *code))
    text = "".join(f.read_text(encoding="utf-8") for f in files)  # bounded: source files
    own = inspect.getsource(_asked) + inspect.getsource(_crash)  #: the board's own part
    return _digest(text + own)


def _digest(text: str) -> str:
    """The digest a kept piece's code part is named by."""
    return hashlib.sha256(text.encode()).hexdigest()


def remembered(
    store: Store,
    closes: NDArray[np.int64],
    days: tuple[date, ...],
    ask: Callable[[str, judge.Rung], bool],
    costs: judge_book.Costs | None = None,
    capital: int = judge.CAPITAL,
) -> Callable[[str, judge.Rung], bool]:
    """`ask`, each answer kept in the store under the strategy, the rung, its marks and code, the
    prices, the capital, the costs and the number library's version: one part changed asks only
    the answers it touches."""
    base = {
        "prices": hashlib.sha256(closes.tobytes()).hexdigest() + str(closes.shape),
        "days": hashlib.sha256(repr(days).encode()).hexdigest(),
        "capital": str(capital),
        "costs": repr(costs or judge_book.Costs()),
        "numpy": np.__version__,
    }

    codes: dict[str, str] = {}  #: each rung's digest, read once

    def keep(name: str, rung: judge.Rung) -> bool:
        codes.setdefault(rung.name, _code_digest(rung.name))
        parts = {
            **base,
            "code": codes[rung.name],
            "strategy": name,
            "rung": rung.name,
            "marks": repr(rung.marks),
        }
        return store.keep(parts, lambda: b"1" if ask(name, rung) else b"0").data == b"1"

    return keep


def _luck_figure(name: str, closes: NDArray[np.int64], days: tuple[date, ...], mark: float) -> str:
    """The luck rung's figure beside the mark it is judged at, or why the book has nothing to
    judge; then its two marks, a strategy's own merit's (one rule tried) and the many tries', and
    which of them the figure clears. Told, never judged by."""
    book, trades = Holdings(name, closes, days).own_book()
    got = judge_luck.read(book, 0.0, trades, mark)
    if isinstance(got, judge_luck.Nothing):
        return f"; luck: nothing to judge ({got.why})"
    marks = (("own-merit", judge_tries.FLOOR_MARK), ("many-tries", mark))
    each = ", ".join(
        f"{kind} mark {m:.2f} {'cleared' if got.figure >= m else 'not cleared'}"
        for kind, m in marks
    )
    odd = ", but stopped as too good to be true" if RUNG_FILES["luck"].too_good(book) else ""
    return f"; luck figure {got.figure:.2f} (mark {mark}); {each}{odd}"


NOT_YET, EVERY = "; no verdict yet", "; passes every rung"  #: the cells' own close, its place
FINAL = "; final: "  #: taken by the final judge's one answer, said last before the day
#: a row's final words: one of these, or "refused by" and each refusing rung named
PASSED, TRIAL, NONE_YET = "passed", "paper trial", "no answer yet, still to come: "
UNPROVEN = "UNPROVEN"  #: said for any answer of a ladder whose rates are not counted as it is now


class Answered(NamedTuple):
    """One strategy's final answer on the board: the final judge's own (`judge_final.final`), or
    None while a rung is still to come and none has refused it with no route to a trial; what
    every rung asked said, and the rungs still to come."""

    final: judge_final.Final | None
    said: dict[str, judge_final.Said]
    to_come: tuple[str, ...]

    def unproven(self) -> Answered:
        """The same answer from a ladder not proven: no verdict, its refusing rungs still told."""
        if self.final is None:
            return self
        return self._replace(final=self.final._replace(verdict=judge_final.Verdict.UNPROVEN))

    def words(self) -> str:
        """The row's last words: the one answer, each refusing rung named, or the rungs to come."""
        if self.final is None:
            return FINAL + NONE_YET + ", ".join(self.to_come)
        refused = ", ".join(self.final.refused)
        if self.final.verdict is judge_final.Verdict.UNPROVEN:
            return f"{FINAL}{UNPROVEN}, " + (f"refused by {refused}" if refused else "none refused")
        if self.final.verdict is judge_final.Verdict.PASSED:
            return FINAL + PASSED
        if self.final.verdict is judge_final.Verdict.PAPER_TRIAL:
            return f"{FINAL}{TRIAL} (short of the mark: {refused})"
        return f"{FINAL}refused by {refused}"


def answered(
    name: str,
    up: tuple[judge.Rung, ...],
    cells: dict[str, Cell],
    closes: NDArray[np.int64],
    days: tuple[date, ...],
) -> Answered:
    """The final judge asked of one strategy's row: each rung's kept answer, with luck's and
    survival's figure and mark (and survival's size) read beside as the final judge reads them.
    Refused at once when a rung refuses with no route to a trial; passed or put on trial only when
    no rung is still to come (one the door names, or the judge writes, that the board does not
    ask); else no answer yet."""
    said = {r.name: _said(name, r, cells[r.name].answer, closes, days) for r in up}
    owed = (set(judge.OWNER.values()) | {r.name for r in judge.WRITTEN}) - set(said)
    got = judge_final.final(said, said)
    if owed and got.verdict is not judge_final.Verdict.REFUSED:
        return Answered(None, said, tuple(sorted(owed)))
    return Answered(got, said, tuple(sorted(owed)))


PAPER_ASKS = (judge_final.MARKET, "command", "alive")  #: the rungs with a question for paper alone


def _said(
    name: str, rung: judge.Rung, answer: bool, closes: NDArray[np.int64], days: tuple[date, ...]
) -> judge_final.Said:
    """One rung's kept answer as the final judge takes it."""
    marks = dict(rung.marks)
    if rung.name == judge_final.WALK:  #: its own file's read: the figure a trial is read from
        return judge_final.Said(
            answer, *RUNG_FILES[rung.name].read(Holdings(name, closes, days), marks)
        )
    if rung.name in PAPER_ASKS and not answer:  #: what it asks of a paper trial, asked after a no
        paper = RUNG_FILES[rung.name].holdings(Holdings(name, closes, days), marks, paper=True)
        return judge_final.Said(answer, paper=paper)
    if rung.name not in (judge_final.LUCK, judge_final.SURVIVAL):
        return judge_final.Said(answer)
    book, trades = Holdings(name, closes, days).own_book()
    if rung.name == judge_final.SURVIVAL:  #: its own file's read, found as the board finds it
        survival = RUNG_FILES[rung.name]
        per = survival.per_year(trades, book)
        got = survival.read(book, survival.SURVIVAL_SEED, per, limit=marks["limit"])
        return judge_final.Said(answer, got.figure, got.mark, got.size)
    luck = judge_luck.read(book, 0.0, trades, marks["mark"])
    figure = luck.figure if isinstance(luck, judge_luck.Read) else None
    return judge_final.Said(answer, figure, marks["mark"])


def _marked(rungs: Iterable[judge.Rung], mark: float) -> tuple[judge.Rung, ...]:
    """The rungs, luck's at the mark its tries raise it to."""
    return tuple(r._replace(marks=(("mark", mark),)) if r.name == "luck" else r for r in rungs)


def asked_whole(name: str, closes: NDArray[np.int64], days: tuple[date, ...]) -> Answered:
    """Every rung of `BOARD_RUNGS` asked of one strategy's holdings, one try made, and joined, each
    by the same hands as a row of the board (`extend`, `_asked`, `answered`): what the count of the
    ladder's pass rates asks (`judge_rates`), so a rung added to the board is counted at once."""
    _ladder_whole()
    up = _marked(BOARD_RUNGS, judge_tries.mark(1))
    kept = extend({}, up, partial(_asked, closes=closes, days=days), FILED, names=(name,))
    if name not in kept:
        raise Hung(f"{name}: not answered in {HUNG_AFTER:g}s")
    return answered(name, up, kept[name], closes, days)


def _told(
    up: tuple[judge.Rung, ...],
    kept: Kept,
    closes: NDArray[np.int64],
    days: tuple[date, ...],
    keep: Path | None,
    judged: date,
) -> dict[str, str]:
    """Each answered strategy's closing words: its ladder's code mark, then its final answer, one
    given by a ladder not proven (`judge_counted.standing`, read under `keep`) reading UNPROVEN.
    With `keep`, each answer is kept once by its one writer, and each rung's figure beside its
    mark by `judge_results`' own, a strategy with none yet keeping nothing, nor a month-end form
    of the four, which no reader of kept answers knows (`NOT_KEPT`)."""
    ladder = judge_counted.standing(keep)
    told = {name: answered(name, up, cells, closes, days) for name, cells in kept.items()}
    if not ladder.proven:
        told = {name: one.unproven() for name, one in told.items()}
    bench, cards = dict[str, str](), card_board.names()
    for name, one in told.items():
        if keep is not None and one.final is not None and not name.endswith(AT_MONTH_ENDS_TAIL):
            at = datetime.combine(judged, datetime.min.time())
            sha = cell.code_version(module="lab.judge_board")
            judge_final.record(keep, name, one.final, one.said, at, sha, ladder.ladder)
            rungs = judge_results.figures(Holdings(name, closes, days), up, one.said)
            verdict = one.final.verdict.value
            judge_results.keep(keep, name, verdict, rungs, judged, ladder.ladder)
            if name in cards:
                bench[name] = _seat(keep, Holdings(name, closes, days), rungs, one.final, ladder)
    label = judge_catalogue.label  #: a machinery test's own words, or none
    return {
        name: label(name)
        + bench.get(name, "")
        + ladder.words()
        + (NOT_SEEN if unseen(days) else SEEN)
        + one.words()
        for name, one in told.items()
    }


def _seat(
    keep: Path,
    h: Holdings,
    rungs: judge_bench.Rungs,
    got: judge_final.Final,
    ladder: judge_counted.Standing,
) -> str:
    """THE PAPER BENCH'S DOOR asked of a card's answer as it is kept: with its gain after plain
    costs, the size the final judge named, and the mark of the row judged; the row's words."""
    gain = judge_costs.read(h.closes, h.held(), judge.CAPITAL, judge_book.Costs(), how=h.how).gain
    said = {"verdict": got.verdict.value, "size": got.size, "ladder": ladder.ladder}
    row = card_freeze.mark(h.name)
    return judge_bench.keep(keep, h.name, rungs, float(gain), **said, row=row).words()


SEEN, NOT_SEEN = "; last year seen", "; last year not seen"  #: what a row says of the sealed year


def unseen(days: Sequence[date]) -> list[date]:
    """New York's sessions of the sealed last year that these days lack, oldest first."""
    seal = history_bars.SEALED_TO
    year = venues.sessions("US", seal + timedelta(1), seal + history_bars.VAULT)
    return sorted(set(year) - set(days))


def keep_last_year(data: Path, name: str, board: Sequence[str], judged: date) -> None:
    """Keep the final answer the board's own row gave a strategy on its last year opened. A row with
    none (hung, or a rung still to come), or one not judged on every session of that year, is no
    pass."""
    from lab import judge_trial  #: it reads this board's own kept answers

    head, _, said = board[0].removesuffix(f"; judged {judged}").rpartition(FINAL)
    if not head.startswith(f"{name}: "):
        said = "no answer"
    elif not head.endswith(SEEN):
        said = "no answer, its last year was not in the prices"
    at = datetime.combine(judged, datetime.min.time())
    judge_trial.answer_last_year(data, name, said, at)


def _cells(name: str, up: tuple[judge.Rung, ...], cells: dict[str, Cell]) -> str:
    """The row's cells and rungs still to come, the cells' own close left for the final answer."""
    said = judge.row(name, judge.WRITTEN, up, partial(_kept_answer, cells=cells))
    return said.removesuffix(NOT_YET).removesuffix(EVERY)


def _kept_answer(rung: judge.Rung, cells: dict[str, Cell]) -> bool:
    """A rung's kept answer in one strategy's row."""
    return cells[rung.name].answer


def _untested(h: Holdings) -> str:
    """The row's words for the named crashes its strategy's whole history cannot test."""
    return judge_board_crash.said(h.days, h.warm)


def _crash(name: str, closes: NDArray[np.int64], days: tuple[date, ...], _: object) -> bool:
    """The crash rung of a strategy's own book, at the price it trades at, once its own warm-up is
    over."""
    h = Holdings(name, closes, days).whole
    book, named = h.book(judge.CAPITAL, judge_book.Costs()), judge_board_crash.named(h.days, h.warm)
    rung = EVERY_FILE["crash"]
    return bool(rung.read(book, judge.CAPITAL, named) is rung.Verdict.SURVIVED)


_BY_CLOSES: dict[str, Callable[[str, NDArray[np.int64], tuple[date, ...], dict[str, float]], bool]]
_BY_CLOSES = {"crash": _crash}  #: rungs the board asks by its own hand


def _asked(name: str, rung: judge.Rung, closes: NDArray[np.int64], days: tuple[date, ...]) -> bool:
    """One rung's answer for one strategy's own holdings; a rung the board cannot yet ask of a
    strategy is refused, never answered for it."""
    if rung.name in _BY_CLOSES:
        return _BY_CLOSES[rung.name](name, closes, days, dict(rung.marks))
    if rung.name not in RUNG_FILES:
        raise NotImplementedError(f"{rung.name}: not yet asked of a strategy's holdings")
    h = Holdings(name, closes, days)
    h = h.whole if rung.name == "stress" else h  #: a fall is a fall, whenever; a gain is not
    return bool(RUNG_FILES[rung.name].holdings(h, dict(rung.marks)))


NOT_KEPT = (
    "not kept: a month-end form is ranked, ticketed and counted toward the A-GATE only as its"
    " daily strategy"
)
NOT_TRADED = "traded beside: not read, the desk trades the four's daily decisions, never these"


def beside_traded(
    only: str | None, got: tuple[str, ...], beside: Callable[[tuple[str, ...]], tuple[str, ...]]
) -> tuple[str, ...]:
    """The board's rows with the traded lines' figure `beside` reads, except for a month-end form
    of the four, whose rows say why they have none: the desk's traded decisions are daily ones."""
    if only is not None and only.endswith(AT_MONTH_ENDS_TAIL):
        return (*got, f"{only}: {NOT_TRADED}")
    return beside(got)


OPEN_LAST_YEAR = "--open-last-year"


def _asked_for(argv: Sequence[str]) -> tuple[str | None, bool]:
    """The one name a command judges, None for the four, and whether its last year is to be opened:
    the name opened is the name judged, so a second name, or none to open for, is refused."""
    opened = argv[:1] == [OPEN_LAST_YEAR]
    names = argv[1:] if opened else argv
    if len(names) > 1 or (opened and not names) or any(name.startswith("--") for name in names):
        raise Refused(f"one name at a time, {OPEN_LAST_YEAR} for that one alone, not {list(argv)}")
    return (names[0] if names else None), opened


def _lacking(name: str, door: Callable[[Line], Sequence[Bar]]) -> str | None:
    """The first of the board's funds with a session of the last year missing, and which, its days
    alone looked at: no look is spent on a year that is not there. A card's row is asked on its own
    funds, and may not be judged at all."""
    if name in card_board.names():
        if why := card_board.gate(name):
            return why
        try:
            missing = unseen(card_board.read(name, door).days)
        except card_board.Waits as lacks:
            return str(lacks)
        return f"its funds have no bar on {missing[0]}" if missing else None
    for fund in funds():
        bars = door(replace(fund, symbol=fund.symbol + TAG))
        if lacking := unseen([bar.day for bar in bars]):
            return f"{fund.symbol} has no bar on {lacking[0]}, {len(lacking)} such days"
    return None


def _door(data: Path, only: str | None, opened: bool) -> Callable[[Line], Sequence[Bar]]:
    """The command's prices: the last year sealed, but for the one look at it a strategy the ladder
    passed is given, written down before a price of it is given."""
    if not opened:
        return history_bars.reader(data, sealed=True)
    from lab import judge_trial  #: it reads this board's own kept answers

    name = str(only)
    try:
        return judge_trial.open_last_year(data, name, datetime.now(UTC), partial(_lacking, name))
    except ValueError as why:
        raise Refused(f"the last year stays sealed: {why}") from why


#: the command: `python -m lab.judge_board [<name> | --names | --open-last-year <name>]`
if __name__ == "__main__":
    if sys.argv[1:] == ["--names"]:  #: judges nothing: how many names, then one a line
        every = askable()
        sys.stdout.write(chr(10).join((f"NAMES {len(every)}", *every)) + chr(10))
        sys.exit(0)
    try:
        data = Path(os.environ["KESTREL2_DATA"])
        only, opened = _asked_for(sys.argv[1:])
        reader = _door(data, only, opened)
        got = command(
            reader,
            today := date.today(),
            store=Store(data / "judge_kept"),
            only=only,
            keep=data,
        )
        if opened:
            keep_last_year(data, str(only), got, today)
        from lab import judge_traded  #: it reads this board, so it is read when told

        pounds = partial(history_bars.pounds, data)
        got = beside_traded(only, got, partial(judge_traded.beside, door=reader, pounds=pounds))
    except Refused as why:
        sys.exit(f"refused: {why}")
    sys.stdout.write(chr(10).join(got) + chr(10))
