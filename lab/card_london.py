"""card_london - A LONDON FUND'S PRICES WITH ITS DIVIDENDS IN, FOR A LONDON ROW.

A fund whose issuer says it pays nothing (PAYS_NOTHING, the issuer's own words and the day they
were read) has them already: its traded prices. Any other is answered only on prices kept
with dividends in and in step with its traded ones, else refused by name, never guessed.
`python -m lab.card_london [FUND ...]` counts those answered, every London fund when none is
named, names each other with its reason, and writes nothing."""

from __future__ import annotations

import os
import sys
from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import date
from pathlib import Path

from desk import bars as store
from desk.lines import NO_TAX, POLLED_LINES, TAG, Line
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
#: a kept copy may lack this many traded days, and sit this many times from the traded price
#: (further is pence read as pounds)
DAYS_MAY_LACK, TIMES_APART = 5, 10


def keep(home: Path) -> None:
    """Keep each held PAYS_NOTHING fund's traded prices as its prices with dividends in too,
    dropping a day its traded ones no longer serve. A fund with none held is left alone."""
    path = history_bars.database(home)
    if not store.files(path)[store.DAILY].is_file():
        return
    paying_nothing = [x for x in _listed().values() if x.symbol in PAYS_NOTHING]
    for line in history_bars.lines(home, paying_nothing):
        traded = store.daily(path, line)
        full = replace(line, symbol=line.symbol + TAG, adjusted=True)
        with store.writing(path) as opened:
            kept = opened.held(full, date.min, date.max)
            opened.daily(full, traded, withdrawn=set(kept) - {bar.day for bar in traded})


def _listed() -> dict[str, Line]:
    """Every London line of the desk's lists, by its ticker."""
    return {x.symbol: x for x in (*POLLED_LINES, *universe.UNIVERSE) if x.venue == "LSE"}


def bars(fund: str, door: Door) -> Sequence[Bar]:
    """The London fund's daily bars with its dividends in, else ValueError saying why not."""
    listed = _listed()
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
    _in_step(fund, kept, listed[fund], door)
    return list(kept)


def _in_step(fund: str, kept: Sequence[Bar], line: Line, door: Door) -> None:
    """ValueError unless the kept copy keeps step with the fund's traded prices (RB-1219)."""
    unknown = f"{fund}: could not tell its kept copy is in step, its traded prices are not held"
    traded = getattr(door, "traded", None)
    if not traded:
        raise ValueError(unknown)
    try:
        plain = traded(line)
    except ValueError as why:
        raise ValueError(f"{unknown}: {why}") from why
    at = {bar.day: bar.close for bar in plain}
    before = [bar.close for bar in plain if bar.day <= kept[-1].day]
    if not before:
        raise ValueError(unknown)
    held = {bar.day for bar in kept}
    lacks = sum(bar.day >= kept[0].day and bar.day not in held for bar in plain)
    if lacks > DAYS_MAY_LACK:
        raise ValueError(f"{fund}: its kept copy lacks {lacks} days its traded prices hold")
    #: every day both hold, and the copy's latest against the last traded by then
    pairs = [(bar.day, bar.close, at[bar.day]) for bar in kept if bar.day in at]
    pairs.append((kept[-1].day, kept[-1].close, before[-1]))
    for day, price, sold in pairs:
        if price > sold * TIMES_APART or sold > price * TIMES_APART:
            raise ValueError(
                f"{fund}: its kept price {price} is over ten times from the traded {sold} on {day}"
            )


def main(argv: Sequence[str], env: Mapping[str, str]) -> int:
    """Say how many of the funds named, or of every London fund, have prices with dividends in,
    and why each other has not. With no history database it could not tell, and says so."""
    home = Path(env["KESTREL2_DATA"])
    held = store.files(history_bars.database(home))[store.DAILY]
    if not held.is_file():
        sys.stdout.write(f"could not tell: there is no history database at {held}\n")
        return 1
    #: a fund pays no purchase tax here; a London share does
    funds = [x.symbol for x in _listed().values() if x.uk_tax == NO_TAX and not x.adjusted]
    asked = tuple(dict.fromkeys(argv or funds))
    door = history_bars.Daily(history_bars.database(home))
    refused = []
    for name in asked:
        try:
            if name in _listed() and name not in funds:
                raise ValueError(f"{name} is no London fund of the desk's lists")
            bars(name, door)
        except ValueError as why:
            refused.append(str(why))
    sys.stdout.write(
        f"{len(asked) - len(refused)} of {len(asked)} London funds have prices with dividends in\n"
    )
    sys.stdout.writelines(f"{why}\n" for why in refused)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], os.environ))
