"""The nightly emission check: silent or crashing strategies, red after three nights."""

import importlib
import importlib.util
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest

from desk.lines import LINES
from desk.strategy import CLOSES, Declared, Timeframe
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


def test_the_nights_command_asks_every_daily_rule_on_stored_prices_and_names_the_red(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    emission = importlib.import_module("lab.emission")

    class Trades:
        declared = Declared(Timeframe.DAILY, None, LINES, CLOSES)

        def step(self, bar: SimpleNamespace, *_: bool) -> bool:
            return bool(bar.close > 1)

    class Quiet(Trades):
        def step(self, *_: object) -> bool:
            return False

    class Broken(Trades):
        def step(self, *_: object) -> bool:
            raise ValueError("no signal")

    class Minutes(Quiet):
        declared = Declared(Timeframe.FIVE_MINUTES, None, LINES, CLOSES)

    book = {"trades": Trades, "quiet": Quiet, "broken": Broken, "minutes": Minutes}
    monkeypatch.setattr(rulebook, "rules", lambda *_: book)
    bars = tuple(SimpleNamespace(close=Decimal(price)) for price in (1, 2, 1))
    monkeypatch.setattr(emission, "stored", lambda _: (lambda _: bars, ("one", "two")))
    for day, red, code in (
        ("2026-12-14", "red: none", 0),
        ("2026-12-15", "red: none", 0),
        ("2026-12-16", "red: broken, quiet", 1),
    ):
        assert emission.main([str(tmp_path), str(tmp_path), day]) == code
        said = capsys.readouterr().out.splitlines()
        assert {"silent: quiet", "not asked: minutes", red} <= set(said)
        assert "crashed: broken: ValueError: no signal" in said
