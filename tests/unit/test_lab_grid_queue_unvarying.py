"""A setting whose trades all gained the same is left out, never the whole file (RB-1114)."""

import json
from decimal import Decimal
from pathlib import Path

from test_lab_grid_queue import FAMILY, _days, _plant

from desk.store import Bar
from lab import grid_queue, universe


def test_a_setting_whose_trades_all_gained_the_same_is_left_out_and_the_rest_are_judged(
    tmp_path: Path,
) -> None:
    line = next(ln for ln in universe.UNIVERSE if (ln.symbol, ln.venue) == ("VUSA", "LSE"))
    p = Decimal(100)
    bars = [Bar(d, p, p, p, p, 1000) for d in _days(1500)]
    folder, path = tmp_path / "grind", tmp_path / grid_queue.WAITING_FILE
    _plant(folder, bars)
    file = folder / f"{FAMILY}-{line.venue}-{line.symbol}.jsonl"
    same = [(5, 11, "100", "102"), (25, 31, "100", "102")]
    rows = [[[30], stop, same] for stop in ("fixed", "support_trail", "atr_ratchet")]
    with file.open("a", encoding="utf-8") as kept:
        kept.write(json.dumps(rows) + "\n")
    tried = sum(len(json.loads(text)) for text in file.read_text("utf-8").splitlines()[1:])

    refused = grid_queue.judge_kept(folder, lambda _: bars, path)

    assert refused == {}, refused
    found = grid_queue.waiting(path)
    assert found, "the planted find never reached the waiting list"
    assert {entry.tries for entry in found} == {tried}
