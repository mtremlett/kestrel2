"""ticker_page - ONE PAGE OF A TICKER'S BEST SETTINGS BY YEARLY RETURN AFTER COSTS (RB-912).

His 26 Dec question, "how can i see the results?": the search (`grid_search`) keeps every row,
and this page reads those rows without running anything again. It names the top settings by
yearly return, each beside its worst fall, trades, share of days held, what holding the line
over the same days gave a year after the same costs, and the tries it is the best of."""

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
from lab import grid_search, history_bars, universe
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


def best(found: Searched, bars: Sequence[Priced], n: int) -> tuple[Best, ...]:
    """The n highest yearly returns of the search's rows, highest first; unfigured rows left out."""
    last = len(bars) - 1
    hold = float(bars[-1].close) / float(bars[0].open) * (1 - LEG) ** 2
    holding = hold ** (YEAR / len({day_of(b) for b in bars})) - 1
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
            holding,
            found.tried,
        )
        for r in ranked
    )


def page(
    family: str,
    symbol: str,
    top: Sequence[Best],
    later: Mapping[tuple[tuple[int, ...], str], float | None] | None = None,
) -> str:
    """The page's words: each figure, the tries, and that it was chosen on its own days; with
    `later`, each setting's yearly return on the unused years, or that it was not figured."""
    lines = [f"{symbol}: best {family} settings by yearly return after costs"]
    lines.append("Each figure was chosen on its own days: none was tested on unseen years.")
    for i, b in enumerate(top, 1):
        unseen = ""
        if later is not None:
            got = later.get((b.setting, b.stop))
            words = "not figured" if got is None else f"{got:.1%} a year"
            unseen = f", on later unused years {words}"
        lines.append(
            f"{i}. {b.setting} stop {b.stop}: {b.yearly:.1%} a year, worst fall {b.fall:.1%}, "
            f"{b.trades} trades, in the market {b.held:.0%} of days, holding the line "
            f"{b.holding:.1%} a year, best of {b.tries} tries{unseen}"
        )
    return "\n".join(lines)


def family_page(
    family: str,
    symbol: str,
    bars: Sequence[Priced],
    settings: Sequence[tuple[int, ...]],
    folder: Path,
    first: date,
    span: str = "",
) -> str:
    """Search the bars before `first` alone, keeping its rows in `folder`, and give the family's
    page words; each top three setting is tried again over the bars from `first` on, which never
    chose it. A second call reads the kept rows and runs no setting again."""
    early = [b for b in bars if day_of(b) < first]
    later = [b for b in bars if day_of(b) >= first]
    if not early:
        raise ValueError(f"{symbol}: no bars before {first} to choose settings on")
    folder.mkdir(parents=True, exist_ok=True)
    # kept rows belong to this split alone
    stem = f"{family}-{symbol}{span}-{first}-to-{day_of(bars[-1])}"
    found = grid_search.search(family, early, settings, folder / f"{stem}-early.jsonl")
    top = best(found, early, 3)
    unseen: dict[tuple[tuple[int, ...], str], float | None] = {}
    if later and top:
        file = folder / f"{stem}-later.jsonl"
        tried = grid_search.search(family, later, [b.setting for b in top], file)
        unseen = {(r.setting, r.stop): r.yearly for r in tried.rows}
    return page(family, symbol, top, unseen)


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
    words = family_page(family, symbol, bars, settings, folder, first, span)
    out.write_text(words + "\n", "utf-8")
    return out


def write_every(
    symbol: str,
    bars: Sequence[Priced],
    families: Mapping[str, Sequence[tuple[int, ...]]],
    folder: Path,
    first: date,
    span: str = "",
) -> Path:
    """Write ONE page in `folder` holding each family's own page, word for word, one after
    another, and give its path."""
    pages = [family_page(f, symbol, bars, s, folder, first, span) for f, s in families.items()]
    out = folder / f"{symbol}{span}-every-family.txt"
    out.write_text("\n\n".join(pages) + "\n", encoding="utf-8")
    return out


def find(name: str) -> Line:
    """The line a typed name means: any case, `.L` for London, a bare name New York's when both
    exist; every line he holds or watches counts as well as the research list."""
    base = name.upper()
    london = base.endswith(".L")
    base = base.removesuffix(".L")
    lists = (universe.SP500, universe.NASDAQ100, universe.MIDCAP400, universe.SMALLCAP600)
    every = (
        *(each for one in lists for each in one),
        *universe.RUSSELL,
        *universe.FTSE350,
        *universe.ETFS,
        *universe.BROADS,
        *universe.UNIVERSE,
        *universe.WATCHLIST,
        *STUDIED,
        *LINES,
    )
    kinds = ("LSE",) if london else ("US", "LSE")
    for venue in kinds:
        for each in every:
            if each.symbol == base and each.venue == venue:
                return each
    raise ValueError(f"{name}: no line of that name is held, watched or on the research list")


def main(argv: Sequence[str], env: Mapping[str, str]) -> int:
    """`python -m lab.ticker_page [ema_cross] VUSA [1h]`: the line's sealed bars, daily or of
    the hour named after the ticker, the earlier two thirds of the days choosing and the last
    third unused, the page in the data folder; a ticker alone gives one page of every family."""
    args = list(argv)
    hour = args.pop() if len(args) > 1 and args[-1] == "1h" else ""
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
    ranges = grid_search.WHOLE_RANGES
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
