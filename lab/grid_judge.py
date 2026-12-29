"""grid_judge - THE ONE JUDGING OF THE SEARCH'S KEPT RESULTS (RB-1114).

Each line's kept file is judged for each of his stops apart, picking on the earlier two thirds of
the line's bars and testing on the last third, every trade after both legs' costs by the first
rung's own rule; the plateau rule names the centre. A trade still open, or straddling the cut, is
counted in neither third. A setting whose closed trades on either half all gained the same is left
out: there is no spread to judge it by. It still counts among the tries.
The plateau is judged on the neighbourhood the family's wave declares (`lab/search_waves.py`):
other settings the file holds are tries only. A file holding none of it, or nothing that can be
judged, is refused by name, never passed as holding no find.
`judge` answers the command (`lab/grid_queue.py`) and `halves` answers kept rows in hand: one
rule for what is left out.
"""

from __future__ import annotations

import copy
import hashlib
import json
from collections.abc import Sequence
from decimal import Decimal
from pathlib import Path

from desk.lines import Line
from desk.orders import Charges
from desk.store import Bar
from lab import grid_finds, grid_search, rung, search_waves, universe
from lab.cell import Cell, Key, Trade
from lab.grid_finds import Found
from lab.grid_search import Priced, day_of
from lab.plateau import Grid, Setting
from lab.rung import Priced as Costed
from lab.rung import Verdict

#: The family a cell is made under before it is renamed, and when the caller gives none.
NAMING_FAMILY = "price_vs_ema_vs_time"

#: A closed trade: the bar it was bought on, the bar it was sold on, the two prices.
Made = tuple[int, int, Decimal, Decimal]


def key_of(family: str, bars: Sequence[Priced]) -> str:
    """The key line the grind wrote at the head of its file (`grid_search.search`)."""
    return f"{family} {hashlib.sha256(repr(tuple(bars)).encode()).hexdigest()}"


def _verdict(
    base: Cell,
    key: str,
    setting: Setting,
    trades: Sequence[Made],
    bars: Sequence[Priced],
) -> Verdict:
    """The first rung's verdict on trades, each priced at both opens less both legs' costs. The
    cell is the family's own, named by the setting."""
    cell = _named(base, f"{base.strategy}{setting}")
    costs = Charges(2 * Decimal(str(grid_search.LEG)), *(Decimal(0),) * 4)
    priced = tuple(
        Costed(
            Trade(day_of(bars[b]), day_of(bars[s])),
            1,
            Decimal(1),
            sold / bought,
            costs,
            (day_of(bars[b]), day_of(bars[s])),
            None,
        )
        for b, s, bought, sold in trades
    )
    return rung.verdict(Key(cell, "grid_queue", key), priced)


def _named(base: Cell, name: str) -> Cell:
    """The cell under a name the constructor may not know (a setting off the rule book's ranges,
    a wave the lab's book of strategies does not hold): only its name tells a cell apart."""
    cell = copy.copy(base)
    object.__setattr__(cell, "strategy", name)
    return cell


def _rows(file: Path, key: str) -> list[tuple[Setting, str, list[Made]]]:
    """The kept rows of a file written for these bars, each trade still open dropped; a file
    written for any other bars is refused."""
    with file.open(encoding="utf-8") as lines:
        if (head := json.loads(next(lines))) != key:
            raise ValueError(f"{file}: written for {head}, not {key}: not judged")
        return [
            (tuple(setting), stop, [_made(*trade) for trade in trades if trade[1] is not None])
            for line in lines
            for setting, stop, trades, *_ in json.loads(line)
        ]


def _made(bought: int, sold: int, paid: str, got: str) -> Made:
    """One closed trade as the grind kept it: its two bar numbers and its two prices."""
    return bought, sold, Decimal(paid), Decimal(got)


def _both(
    base: Cell, key: str, rows: Sequence[tuple[Setting, str, list[Made]]], bars: Sequence[Priced]
) -> dict[tuple[str, Setting], tuple[Verdict, Verdict]]:
    """Each setting under each stop judged twice: on the trades bought and sold before the cut
    at two thirds of the bars (the picking years) and on those bought after it (the later
    years); a trade across the cut counts in neither. A setting whose closed trades on either
    half all gained the same is left out."""
    cut = len(bars) * 2 // 3
    return {
        (stop, setting): (
            _verdict(base, key, setting, _part(trades, cut, 0), bars),
            _verdict(base, key, setting, _part(trades, cut, 1), bars),
        )
        for setting, stop, trades in rows
        if not any(_unvarying(_part(trades, cut, n)) for n in (0, 1))
    }


def _part(trades: Sequence[Made], cut: int, later: int) -> list[Made]:
    """The trades sold before the cut (0), or bought from it on (1)."""
    return [t for t in trades if (t[0] >= cut if later else t[1] < cut)]


def _unvarying(trades: Sequence[Made]) -> bool:
    """Two or more trades all gaining the same: the rung can find no spread to judge them by, so
    the setting could not be worked out and is left out."""
    return len(trades) > 1 and len({sold / bought for _, _, bought, sold in trades}) == 1


def halves(
    rows: Sequence[grid_search.Row], bars: Sequence[Bar], base: Cell | None = None
) -> dict[tuple[str, Setting], tuple[rung.Answer, rung.Answer]]:
    """The first rung's answer for each kept setting on the picking years and on the later years,
    after both legs' costs; a setting whose rows could not be worked out (refused, or a half
    whose trades all gained the same) is left out. The cell
    is the caller's, or the first family's on the first line of the universe."""
    cell = base or Cell(NAMING_FAMILY, universe.UNIVERSE[0], bars[0].day, bars[-1].day)
    kept = [(r.setting, r.stop, _closed(r)) for r in rows if not r.refused]
    return {k: (a.answer, b.answer) for k, (a, b) in _both(cell, "halves", kept, bars).items()}


def _closed(row: grid_search.Row) -> list[Made]:
    """The closed trades of a row, each still open dropped."""
    return [_made_of(t) for t in row.trades if t[1] is not None]


def _made_of(trade: grid_search.Trade) -> Made:
    """A closed trade of a row: its bars and prices, the sale known."""
    bought, sold, paid, got = trade
    if sold is None or got is None:
        raise ValueError(f"a trade bought on bar {bought} is still open: it has no sale")
    return bought, sold, paid, got


def judge(
    file: Path, line: Line, bars: Sequence[Priced], timeframe: str
) -> tuple[int, list[tuple[str, Found]]]:
    """Judge each stop of one line's kept file apart: the count of every row the file holds, as
    the tries, and what each stop found. A file with no setting to judge is refused."""
    family = file.stem.split("-")[0]
    grid_search.refuse_sealed(bars)
    key = key_of(family, bars)
    rows = _rows(file, key)
    declared = set(search_waves.settings(family)) if family in search_waves.WAVES else set()
    near = [row for row in rows if row[0] in declared]
    if not near:
        raise ValueError(f"{file}: holds no setting of its neighbourhood: not judged")
    grid: Grid = search_waves.GRIDS[family]
    base = _named(Cell(NAMING_FAMILY, line, day_of(bars[0]), day_of(bars[-1])), family)
    both = _both(base, key, near, bars)
    if not both:
        raise ValueError(f"{file}: holds no setting that can be judged: not judged")
    found: list[tuple[str, Found]] = []
    for stop in dict.fromkeys(stop for stop, _ in both):
        picking = {setting: v[0] for (kept, setting), v in both.items() if kept == stop}
        later = {setting: v[1] for (kept, setting), v in both.items() if kept == stop}
        found.append((stop, grid_finds.judge(grid, picking, later, timeframe)))
    return len(rows), found
