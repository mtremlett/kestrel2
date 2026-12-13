"""ladder_sets - THE LADDER'S SETS AS A COMMAND, the `python -m lab.ladder` door: `SETS` names each
set by its word, its plan and its judge, each set in its own module, so a new set is a new file and
one row here. Nothing runs set EPON (`lab/ladder_set_epon.py`); `first` set 1, `leveraged` set LEV,
`intraday` set INTRADAY (five-minute rules), `variants`
names set VAR's trials and `trawl` judges the trawl's winners (set
TRAWL); `ten1` to `ten3` pool the catalogue rules in sets of ten;
`gap` studies his lines' nights against their days (set GAP); `power` reads the ladder's
power curve on planted edges and noise (set POWER, `lab/power.py`). Every table is PRE-REVIEW until
the blind review (R-RUNNER-40) is clean. A set that ends with its `SET` line is told to his phone
once (LAD-09), through the one door. A set refused by its pre-flight for gaps in its inputs exits
`WAITS` (3) for the store's next fill.
"""

from __future__ import annotations

import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import partial
from pathlib import Path

from desk import messenger
from lab import (
    folds,
    intraday,
    ladder,
    ladder_pool,
    ladder_set_epon,
    ladder_set_first,
    ladder_set_gap,
    ladder_set_lev,
    ladder_set_simple,
    ladder_set_tens,
    ladder_set_trawl,
    ladder_set_var,
    power,
)
from lab.ladder import FOLDER, Plan
from lab.ladder_set_epon import EPON as EPON
from lab.ladder_set_lev import LEV as LEV
from lab.ladder_set_var import VAR as VAR
from lab.ladder_table import NL

#: The command's exit when a set's pre-flight finds gaps in its inputs (`folds.Gaps`): it waits for
#: the greenkeeper's next fill of the store, an event; never 1, a fault, which halts the job.
WAITS = 3


@dataclass(frozen=True)
class Set:
    """A set the command runs: its plan (None when it keeps no results file for `ladder.door` to
    read), its judge from the data folder, and whether its answer is told to his phone."""

    plan: Plan | None
    judge: Callable[[Path], str]
    told: bool = True


#: Every set by the word that names it, in the order the refusal lists them. `ladder.door` and
#: `lab/chain.py` read EPON, LEV and VAR here.
SETS = {
    "": Set(EPON, ladder_set_epon.judge),
    "first": Set(ladder.FIRST, ladder_set_first.judge),
    "leveraged": Set(LEV, ladder_set_lev.judge),
    "intraday": Set(
        None, lambda home: intraday.judge_set(home, ladder_set_epon.store(home).pounds)
    ),
    "ten1": Set(ladder_set_tens.PLANS[0], partial(ladder_set_tens.judge, n=1)),
    "ten2": Set(ladder_set_tens.PLANS[1], partial(ladder_set_tens.judge, n=2)),
    "ten3": Set(ladder_set_tens.PLANS[2], partial(ladder_set_tens.judge, n=3)),
    "simple": Set(ladder_set_simple.SIMPLE, ladder_set_simple.judge),
    "variants": Set(VAR, ladder_set_var.entered, told=False),  #: reads no bars
    "trawl": Set(ladder_set_trawl.TRAWL, ladder_set_trawl.judge),
    "gap": Set(None, ladder_set_gap.judge),  #: his lines, the night against the day: a study
    "power": Set(None, power.judge),  #: the ladder's power curve (O335), only after EPON ends
}


def told(home: Path, said: str, now: datetime, door: Callable[[], messenger.Post]) -> str:
    """A finished set's summary sent once a day for each `SET` line it ends with (a set judged
    again to another answer is told again), through `messenger.send`, its record in the ladder's
    folder; a set with no `SET` line (cells left unjudged) is not told. Its line says
    the message's number, or why his phone was not told."""
    ended = [one for one in said.split(NL) if one.startswith("SET ")]
    if not ended:
        return "telegram: not told, the set ended with no SET line"
    try:
        sent = messenger.send(home / FOLDER, now, f"ladder {now.date()} {ended[-1]}", said, door())
    except (ValueError, messenger.Undelivered) as why:
        return f"telegram: NOT TOLD, {why}"
    return f"telegram: told, message {sent.number}"


def main(
    env: Mapping[str, str],
    argv: Sequence[str] = (),
    door: Callable[[Mapping[str, str]], messenger.Post] = messenger.telegram,
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> int:
    """The set `argv` names in `SETS`, judged and said. The sets run on the pool (R-RUNNER-110):
    every core but two. A finished set is told to his phone by `told`; 1 when it could not be.
    A set whose inputs have gaps exits `WAITS`, told on stderr, nothing written."""
    if not env.get("KESTREL2_DATA"):
        sys.exit("ladder: KESTREL2_DATA names no data folder, so the set has no home")
    home = Path(env["KESTREL2_DATA"])
    words = [word for word in SETS if word]
    if list(argv) not in [[word] if word else [] for word in SETS]:
        named = ", ".join(f"`{word}`" for word in words[:-1]) + f" or `{words[-1]}`"
        sys.exit(f"ladder: {list(argv)} is no set; the command takes nothing, {named}")
    if not SETS[argv[0] if argv else ""].told:
        sys.stdout.write(_judged(home, argv) + NL)
        return 0
    try:
        said = _judged(home, argv)
    except folds.Gaps as gaps:  #: no table, no phone: the set waits for the store's next fill
        sys.stderr.write(f"ladder: the set waits for the store's next fill: {gaps}{NL}")
        raise SystemExit(WAITS) from None
    except ladder_pool.Stopped as stopped:  #: the runner's own ask: no table, no phone, not red
        sys.stdout.write(f"{stopped}{NL}")
        return 0
    sys.stdout.write(said + NL)
    phone = told(home, said, now(), partial(door, env))
    sys.stdout.write(phone + NL)
    return int("NOT TOLD" in phone)


def _judged(home: Path, argv: Sequence[str]) -> str:
    """The set named by `argv` judged, and what it said."""
    return SETS[argv[0] if argv else ""].judge(home)
