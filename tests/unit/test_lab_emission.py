"""The nightly emission check: silent or crashing strategies, red after three nights."""

import importlib
import importlib.util
from datetime import date, timedelta
from pathlib import Path

from lab import rulebook


def test_a_strategy_silent_or_crashing_three_nights_running_is_red_by_name(tmp_path: Path) -> None:
    assert (
        importlib.util.find_spec("lab.emission") is not None
    ), "no nightly emission check: nothing lists a strategy that fires nothing or crashes"
    emission = importlib.import_module("lab.emission")
    quiet, broken, *_ = sorted(rulebook.rules())
    asked: set[str] = set()

    def signals(name: str) -> int:
        asked.add(name)
        if name == broken:
            raise ValueError("no bars")
        return 0 if name == quiet else 3

    first = date(2026, 12, 14)
    record = tmp_path / "emission.jsonl"
    nights = [emission.night(signals, record, first + timedelta(n)) for n in range(3)]
    assert asked == set(rulebook.rules()), "every strategy in the rule book is asked"
    assert tuple(nights[0].silent) == (quiet,)
    assert dict(nights[0].crashed) == {broken: "ValueError: no bars"}
    assert not nights[0].red and not nights[1].red, "red only on the third night running"
    assert set(nights[2].red) == {quiet, broken}

    again = tmp_path / "again.jsonl"
    repeats = [emission.night(signals, again, first) for _ in range(3)]
    assert not repeats[-1].red, "one night run three times is one night"

    healed = emission.night(lambda _name: 3, record, first + timedelta(3))
    assert not healed.red and not healed.silent and not healed.crashed
