"""card_london - A LONDON FUND'S PRICES WITH ITS DIVIDENDS IN, FOR A LONDON ROW.

A fund whose issuer says it pays nothing (PAYS_NOTHING, the issuer's own words and the day they
were read) has them already: its traded prices. Any other is answered only on prices kept
with dividends in, and one with neither is refused by name, never guessed.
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
from desk.lines import NO_TAX, TAG
from lab import history_bars
from lab.card_board import PAYS_NOTHING, london_bars, london_lines

bars = london_bars  #: the London rule, kept beside the board that reads it


def keep(home: Path) -> None:
    """Keep each held PAYS_NOTHING fund's traded prices as its prices with dividends in too,
    dropping a day its traded ones no longer serve. A fund with none held is left alone."""
    path = history_bars.database(home)
    if not store.files(path)[store.DAILY].is_file():
        return
    paying_nothing = [x for x in london_lines().values() if x.symbol in PAYS_NOTHING]
    for line in history_bars.lines(home, paying_nothing):
        traded = store.daily(path, line)
        full = replace(line, symbol=line.symbol + TAG, adjusted=True)
        with store.writing(path) as opened:
            kept = opened.held(full, date.min, date.max)
            opened.daily(full, traded, withdrawn=set(kept) - {bar.day for bar in traded})


def main(argv: Sequence[str], env: Mapping[str, str]) -> int:
    """Say how many of the funds named, or of every London fund, have prices with dividends in,
    and why each other has not. With no history database it could not tell, and says so."""
    home = Path(env["KESTREL2_DATA"])
    held = store.files(history_bars.database(home))[store.DAILY]
    if not held.is_file():
        sys.stdout.write(f"could not tell: there is no history database at {held}\n")
        return 1
    #: a fund pays no purchase tax here; a London share does
    funds = [x.symbol for x in london_lines().values() if x.uk_tax == NO_TAX and not x.adjusted]
    asked = tuple(dict.fromkeys(argv or funds))
    door = history_bars.Daily(history_bars.database(home))
    refused = []
    for name in asked:
        try:
            if name in london_lines() and name not in funds:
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
