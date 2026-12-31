"""The one nightly command, started as the desk starts it, over made-up fills on disk (RB-794)."""

import json
import os
import subprocess
import sys
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from desk import bars, keeper, order_times
from desk.broker import Fill
from desk.lines import LINES
from desk.spans import Five
from desk.strategy import STRATEGIES
from lab import slippage

REPO = Path(__file__).resolve().parents[2]
DEAR, FAIR = "rsi2_pullback", "bollinger_pullback"


def test_the_command_keeps_a_dated_record_and_names_the_dear_strategy_alone(tmp_path: Path) -> None:
    """Fills at twice the modelled cost are told for that strategy alone, fills at the modelled
    cost are within, and a strategy with no fill is kept as not known, never as a pass."""
    line = next(x for x in LINES if x.currency == "GBP")
    root = tmp_path / "desk"
    root.mkdir()
    market, first = Decimal(100), datetime(2026, 12, 1, 9, 0, tzinfo=UTC)
    probe = Fill("p", f"20261201-{DEAR}-{line.symbol}", line.symbol, 10, market, date(2026, 12, 1))
    table = slippage.charge(line, probe)
    ledger = ["execution_id,order_id,symbol,quantity,price,day"]
    times = [",".join(order_times.COLUMNS)]
    moments = [first + timedelta(days=n) for n in range(slippage.LEAST_FILLS)]
    for name, times_table in ((DEAR, 2), (FAIR, 1)):
        for at in moments:
            order = f"{at:%Y%m%d}-{name}-{line.symbol}"
            price = market * (1 + times_table * table)
            ledger.append(f"{order},{order},{line.symbol},10,{price},{at.date()}")
            times.append(f"{order},fill,{at.isoformat(timespec='milliseconds')},10")
    (root / "ledger.csv").write_text("\n".join(ledger) + "\n", "utf-8")
    (root / order_times.TIMES).write_text("\n".join(times) + "\n", "utf-8")
    with bars.writing(tmp_path / keeper.HOT) as round_:
        round_.five(line, [Five(at, market, market, market, market, 1) for at in moments])

    ran = subprocess.run(  # noqa: S603  # fixed argv
        [sys.executable, "-m", "lab.cost_drift"],
        cwd=REPO,
        env={**os.environ, "KESTREL2_DATA": str(tmp_path)},
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )

    assert ran.returncode == 0, ran.stderr
    said = ran.stdout.strip().splitlines()
    over = [s for s in said if "over the A-GATE's" in s]
    assert len(over) == 1 and over[0].startswith(f"{DEAR}: "), said
    assert said[-1].startswith("cost drift 2026-12: over, 10 fills, "), said[-1]
    kept = (root / "fill_costs.jsonl").read_text("utf-8").splitlines()
    by = {row["strategy"]: row for row in map(json.loads, kept)}
    last = moments[-1].date().isoformat()
    assert (by[DEAR]["verdict"], by[DEAR]["fills"], by[DEAR]["through"]) == ("over", 5, last)
    assert (by[FAIR]["verdict"], by[FAIR]["fills"], by[FAIR]["through"]) == ("within", 5, last)
    for name in set(STRATEGIES) - {DEAR, FAIR}:
        assert (by[name]["verdict"], by[name]["fills"]) == ("not known", 0), by[name]
    pot = json.loads((root / "fill_costs_pot.json").read_text("utf-8"))
    assert (pot["verdict"], pot["fills"], pot["through"]) == ("over", 10, last), pot
