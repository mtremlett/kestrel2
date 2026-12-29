"""cost_drift - HOW FAR THE PAPER FILLS' COST HAS DRIFTED FROM THE COST TABLE, MONTH BY MONTH
(NORTH_STAR M4, RB-1013).

Takes the newest month holding a measured fill and judges that month's measured fills alone, as
the nightly measure judges the pot (`slippage.judge`): the month, how many fills it holds and the
drift, what they cost over what the table said, less one.
A drift over a fifth reads over, over a fifth cheaper under, else within; too
few fills read too few, never within. It changes no rate and writes nothing.
Before the measure it names each fill at a price its line never traded at (`fill_range`);
after it, what each stop sale cost, which needs no fill moment (`stop_cost`).
    python -m lab.cost_drift          checks the fills' prices, measures them, says the drift
"""

from __future__ import annotations

import json
import os
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any

from desk import book, order_times
from lab import fill_range, slippage, stop_cost

DRIFT_LIMIT = Decimal("0.2")  #: the most the fills' cost may differ from the table, as a part


@dataclass(frozen=True)
class Drift:
    """One month's fills beside the cost table."""

    month: str | None  #: YYYY-MM its fills are of; None with no fills
    fills: int
    verdict: str  #: over, under, within or too few
    drift: Decimal | None  #: measured over model, less one; None when too few


def drift(pot: Path) -> Drift:
    """The drift of the kept record at `pot`; a missing record is an error, never within."""
    return of(json.loads(pot.read_text(encoding="utf-8")))  # bounded: one record line


def month_record(home: Path) -> Mapping[str, Any]:
    """The record of the fills measured in the newest month that holds a measured fill."""
    fills, moments = book.fills(home / "desk"), order_times.first_fills(home / "desk")
    prices = slippage.stored(home)
    measured = [f for f in fills if slippage.measure([f], moments, prices)[0]]
    newest = max((f.day.replace(day=1) for f in measured), default=None)
    own = [f for f in measured if f.day.replace(day=1) == newest]
    sent_by = {f.order_id: "month" for f in own}
    judged = slippage.judge(own, moments, prices, sent_by, slippage.LEAST_FILLS)
    none = slippage.Verdict(0, "unjudged", None, None)
    return slippage.record("month", judged.get("month", none))


def of(kept: Mapping[str, Any]) -> Drift:
    """The drift of one record, as `slippage.record` makes it."""
    month = None if kept["through"] is None else kept["through"][:7]
    fills = int(kept["fills"])
    if fills < slippage.LEAST_FILLS or kept["measured_pct"] is None or not kept["model_pct"]:
        return Drift(month, fills, "too few", None)
    model = Decimal(kept["model_pct"])
    if model == 0:
        return Drift(month, fills, "too few", None)
    got = Decimal(kept["measured_pct"]) / model - 1
    verdict = "over" if got > DRIFT_LIMIT else "under" if got < -DRIFT_LIMIT else "within"
    return Drift(month, fills, verdict, got)


def say(got: Drift) -> str:
    """The one last line: month, verdict, fills, and the drift as a whole per cent when judged."""
    head = "cost drift" if got.month is None else f"cost drift {got.month}"
    if got.drift is None:
        return f"{head}: {got.verdict}, {got.fills} fills"
    cent = got.drift * 100
    way = "dearer" if cent >= 0 else "cheaper"
    return f"{head}: {got.verdict}, {got.fills} fills, {abs(cent):.0f}% {way}"


def main(env: Mapping[str, str]) -> int:
    """Name the false fill prices, run the measure that keeps the night's records, say the drift."""
    home = env.get("KESTREL2_DATA")
    if home:  # none: the measure ends the run, naming it
        sys.stdout.write("".join(f"{line}\n" for line in fill_range.told(Path(home))))
    code = slippage.main(env)
    sys.stdout.write("".join(f"{line}\n" for line in stop_cost.told(Path(env["KESTREL2_DATA"]))))
    sys.stdout.write(say(of(month_record(Path(env["KESTREL2_DATA"])))) + "\n")
    return code


if __name__ == "__main__":
    sys.exit(main(os.environ))
