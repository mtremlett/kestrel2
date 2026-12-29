"""ticker_page - ONE PAGE OF A TICKER'S BEST SETTINGS BY YEARLY RETURN AFTER COSTS (RB-912).

His 26 Dec question: the search (`grid_search`) keeps every row; this page reads them, running
nothing again: the top settings, each beside its worst fall, trades, days held, holding the
line over the same days, and the tries it is the best of."""

from __future__ import annotations

import os
import sys
from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from typing import NamedTuple

from desk import bars as desk_bars
from desk.lines import LINES, STUDIED, Line
from desk.spans import EPOCH
from lab import grid_search, history_bars, search_waves, universe
from lab.grid_search import LEG, Priced, Searched, day_of
from lab.worlds import YEAR


class Best(NamedTuple):
    """One setting under one stop, as the page shows it."""

    setting: tuple[int, ...]
    stop: str
    yearly: float
    fall: float
    trades: int  #: closed trades; one still open at the last bar is not counted
    held: float  #: the share of the days it was in the market
    holding: float  #: holding the line over the same days, a year, after the same costs
    tries: int  #: the rows it is the best of


def holding(bars: Sequence[Priced]) -> float:
    """Holding the line, first open to last close, less both legs, a year of the bars' days."""
    grown = float(bars[-1].close) / float(bars[0].open) * (1 - LEG) ** 2
    return float(grown ** (YEAR / len({day_of(b) for b in bars})) - 1)


def best(found: Searched, bars: Sequence[Priced], n: int) -> tuple[Best, ...]:
    """The n highest yearly returns of the search's rows; unfigured rows left out."""
    last = len(bars) - 1
    held = holding(bars)
    figured = [r for r in found.rows if r.yearly is not None and r.fall is not None]
    ranked = sorted(figured, key=lambda r: r.yearly or 0.0, reverse=True)[:n]
    return tuple(
        Best(
            r.setting,
            r.stop,
            r.yearly or 0.0,
            r.fall or 0.0,
            sum(1 for t in r.trades if t[1] is not None),
            sum((last if sold is None else sold) - bought for bought, sold, *_ in r.trades)
            / len(bars),
            held,
            found.tried,
        )
        for r in ranked
    )


OWN_DAYS = "Each figure was chosen on its own days: none was tested on unseen years."


def _figures(b: Best) -> str:
    """One setting's figures: what it made, beside what it took and what holding made."""
    return (
        f"{b.setting} stop {b.stop}: {b.yearly:.1%} a year, worst fall {b.fall:.1%}, "
        f"{b.trades} trades, in the market {b.held:.0%} of days, holding the line "
        f"{b.holding:.1%} a year, best of {b.tries} tries"
    )


def page(
    family: str,
    symbol: str,
    top: Sequence[Best],
    later: Mapping[tuple[tuple[int, ...], str], float | None] | None = None,
    later_holding: float | None = None,
) -> str:
    """The page's words; with `later`, each setting's yearly return on the unused years,
    ending with `later_holding`, what holding the line made a year over those same days."""
    lines = [f"{symbol}: best {family} settings by yearly return after costs"]
    lines.append(OWN_DAYS)
    for i, b in enumerate(top, 1):
        unseen = ""
        if later is not None:
            got = later.get((b.setting, b.stop))
            words = "not figured" if got is None else f"{got:.1%} a year"
            unseen = f", on later unused years {words}"
            if later_holding is not None:
                unseen += f", holding the line {later_holding:.1%} a year"
        lines.append(f"{i}. {_figures(b)}{unseen}")
    return "\n".join(lines)


def _early(
    family: str,
    symbol: str,
    bars: Sequence[Priced],
    settings: Sequence[tuple[int, ...]],
    folder: Path,
    first: date,
    span: str,
) -> tuple[list[Priced], Searched, str]:
    """The bars before `first`, the family's search of them, and this split's file stem."""
    early = [b for b in bars if day_of(b) < first]
    if not early:
        raise ValueError(f"{symbol}: no bars before {first} to choose settings on")
    folder.mkdir(parents=True, exist_ok=True)
    stem = f"{family}-{symbol}{span}-{first}-to-{day_of(bars[-1])}"
    found = grid_search.search(family, early, settings, folder / f"{stem}-early.jsonl")
    return early, found, stem


def family_page(
    family: str,
    symbol: str,
    bars: Sequence[Priced],
    settings: Sequence[tuple[int, ...]],
    folder: Path,
    first: date,
    span: str = "",
) -> str:
    """The family's page words: chosen on the bars before `first`, its top three tried again
    over the later bars. A second call reads the kept rows."""
    later = [b for b in bars if day_of(b) >= first]
    early, found, stem = _early(family, symbol, bars, settings, folder, first, span)
    top = best(found, early, 3)
    unseen: dict[tuple[tuple[int, ...], str], float | None] = {}
    later_hold: float | None = None
    if later and top:
        later_hold = holding(later)
        file = folder / f"{stem}-later.jsonl"
        tried = grid_search.search(family, later, [b.setting for b in top], file)
        unseen = {(r.setting, r.stop): r.yearly for r in tried.rows}
    return page(family, symbol, top, unseen, later_hold)


def write(
    family: str,
    symbol: str,
    bars: Sequence[Priced],
    settings: Sequence[tuple[int, ...]],
    folder: Path,
    first: date,
    span: str = "",
) -> Path:
    """Write one family's page in `folder` (see `family_page`) and give its path."""
    out = folder / f"{family}-{symbol}{span}.txt"
    out.write_text(family_page(family, symbol, bars, settings, folder, first, span) + "\n", "utf-8")
    return out


def write_every(
    symbol: str,
    bars: Sequence[Priced],
    families: Mapping[str, Sequence[tuple[int, ...]]],
    folder: Path,
    first: date,
    span: str = "",
) -> Path:
    """Write ONE page in `folder`: the three best settings across every family, each the best
    of all the families' tries, then each family's own page; give its path."""
    pages = [family_page(f, symbol, bars, s, folder, first, span) for f, s in families.items()]
    found = {f: _early(f, symbol, bars, s, folder, first, span) for f, s in families.items()}
    tried = sum(x.tried for _, x, _ in found.values())
    pool = [(f, b) for f, (early, x, _) in found.items() for b in best(x, early, len(x.rows))]
    top = sorted(pool, key=lambda p: p[1].yearly, reverse=True)[:3]
    head = [f"{symbol}: best three across every family by yearly return", OWN_DAYS]
    head += [f"{i}. {f} {_figures(b._replace(tries=tried))}" for i, (f, b) in enumerate(top, 1)]
    pages.insert(0, "\n".join(head))
    out = folder / f"{symbol}{span}-every-family.txt"
    out.write_text("\n\n".join(pages) + "\n", encoding="utf-8")
    return out


def find(name: str) -> Line:
    """The line a typed name means: any case, `.L` for London, else New York's first."""
    base = name.upper()
    london = base.endswith(".L")
    base = base.removesuffix(".L")
    sets: list[Sequence[Line]] = [universe.SP500, universe.NASDAQ100, universe.MIDCAP400]
    sets += [universe.SMALLCAP600, universe.RUSSELL, universe.FTSE350, universe.ETFS]
    sets += [universe.BROADS, universe.UNIVERSE, universe.WATCHLIST, STUDIED, LINES]
    every = [each for one in sets for each in one]
    kinds = ("LSE",) if london else ("US", "LSE")
    for venue in kinds:
        for each in every:
            if each.symbol == base and each.venue == venue:
                return each
    raise ValueError(f"{name}: no line of that name is held, watched or on the research list")


def main(argv: Sequence[str], env: Mapping[str, str]) -> int:
    """`python -m lab.ticker_page [ema_cross] VUSA [1h|..]`: sealed bars, the first two thirds of
    the days choosing, each family trying its wave's neighbourhood (`search_waves`); the page is in
    the data folder, a ticker alone giving every wave, in order."""
    args = list(argv)
    frames = [n for n in history_bars.READS if n != desk_bars.DAILY]
    hour = args.pop().lower() if len(args) > 1 and args[-1].lower() in frames else ""
    *named, symbol = args
    home = Path(env["KESTREL2_DATA"])
    line = find(symbol)
    symbol = symbol.upper().removesuffix(".L") + (".L" if line.venue == "LSE" else "")
    path = history_bars.database(home)
    bars: Sequence[Priced]
    if hour:
        end = datetime.combine(history_bars.SEALED_TO + timedelta(1), time(), UTC)
        bars = desk_bars.timed(path, line, hour, EPOCH, end)
    else:
        bars = history_bars.Daily(path, sealed=True)(line)
    days = sorted({day_of(b) for b in bars})
    first = days[len(days) * 2 // 3]
    ranges = {f: search_waves.settings(f) for f in named[:1] or search_waves.WAVES}
    folder = home / "pages"
    span = f"-{hour}" if hour else ""
    if named:
        where = write(named[0], symbol, bars, ranges[named[0]], folder, first, span)
    else:
        where = write_every(symbol, bars, ranges, folder, first, span)
    sys.stdout.write(f"{where}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], os.environ))
