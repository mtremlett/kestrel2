"""cost_drift - HOW FAR THE PAPER FILLS' COST HAS DRIFTED FROM THE COST TABLE, MONTH BY MONTH
(NORTH_STAR M4, RB-1013).

Reads the pot's fill-cost record the nightly measure keeps (`slippage.keep`) and says the month
its fills reach, how many fills it holds and the drift: what the fills cost over what the table
said, less one. A drift over a fifth reads over, over a fifth cheaper under, else within; too
few fills read too few, never within. It changes no rate and writes nothing.
    python -m lab.cost_drift          measures the night's fills, then says the month's drift
"""

from __future__ import annotations

import json
import os
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from lab import slippage

DRIFT_LIMIT = Decimal("0.2")  #: the most the fills' cost may differ from the table, as a part


@dataclass(frozen=True)
class Drift:
    """The pot's fills of one month beside the cost table."""

    month: str | None  #: YYYY-MM of the last day its fills reach; None with no fills
    fills: int
    verdict: str  #: over, under, within or too few
    drift: Decimal | None  #: measured over model, less one; None when too few


def drift(pot: Path) -> Drift:
    """The drift of the kept pot record at `pot`; a missing record is an error, never within."""
    kept = json.loads(pot.read_text(encoding="utf-8"))  # bounded: one record line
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
    """Run the fill-cost measure, which keeps the night's records, then say the drift."""
    code = slippage.main(env)
    pot = Path(env["KESTREL2_DATA"]) / "desk" / "fill_costs_pot.json"
    sys.stdout.write(say(drift(pot)) + "\n")
    return code


if __name__ == "__main__":
    sys.exit(main(os.environ))
