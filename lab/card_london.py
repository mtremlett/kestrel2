"""card_london - A LONDON FUND'S PRICES WITH ITS DIVIDENDS IN, FOR A LONDON ROW.

A fund whose issuer says it pays nothing (PAYS_NOTHING, the issuer's own words and the day they
were read) has them already: its traded prices. Any other is answered only on prices kept
with dividends in, and one with neither is refused by name, never guessed."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from datetime import date
from pathlib import Path

from desk import bars as store
from desk.lines import POLLED_LINES, TAG
from desk.store import Bar
from lab import history_bars, universe
from lab.card_board import Door

#: A fund whose page cannot be read is left off.
PAYS_NOTHING: dict[str, tuple[str, date]] = {
    # Vanguard's Key Information Document of 23 Aug 2024, IE00BFMXXD54, read in a bank's copy
    # (Vanguard's own sites refuse an automated read); its link is in docs/lanes/grid.md.
    "VUAG": (
        "Income from the ETF Shares will be reinvested and reflected in the price of shares"
        " in the ETF.",
        date(2026, 12, 30),
    ),
    # iShares' own factsheet of Nov 2026, IE00B4ND3602, its file
    # sgln-ishares-physical-gold-etc-fund-fact-sheet-en-gb.pdf
    "SGLN": ("Use of Income : No Income", date(2026, 12, 30)),
}


def keep(home: Path) -> None:
    """Keep each held PAYS_NOTHING fund's traded prices as its prices with dividends in too,
    dropping a day its traded ones no longer serve. A fund with none held is left alone."""
    path = history_bars.database(home)
    if not store.files(path)[store.DAILY].is_file():
        return
    paying_nothing = [x for x in universe.UNIVERSE if x.venue == "LSE" and x.symbol in PAYS_NOTHING]
    for line in history_bars.lines(home, paying_nothing):
        traded = store.daily(path, line)
        full = replace(line, symbol=line.symbol + TAG, adjusted=True)
        with store.writing(path) as opened:
            kept = opened.held(full, date.min, date.max)
            opened.daily(full, traded, withdrawn=set(kept) - {bar.day for bar in traded})


def bars(fund: str, door: Door) -> Sequence[Bar]:
    """The London fund's daily bars with its dividends in, else ValueError saying why not."""
    listed = {x.symbol: x for x in (*POLLED_LINES, *universe.UNIVERSE) if x.venue == "LSE"}
    if fund not in listed:
        raise ValueError(f"{fund} is no London fund of the desk's lists")
    if fund in PAYS_NOTHING:
        traded = getattr(door, "traded", None)
        held = traded(listed[fund]) if traded else ()
        if not held:
            raise ValueError(f"{fund} pays nothing, but its traded prices are not held")
        return list(held)
    missing = f"{fund}: no word of its dividends and no prices kept with them in"
    try:
        kept = door(replace(listed[fund], symbol=fund + TAG, adjusted=True))
    except ValueError as why:  #: the door's own word for a line it lacks
        raise ValueError(f"{missing}: {why}") from why
    if not kept:
        raise ValueError(missing)
    return list(kept)
