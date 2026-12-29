"""The market weather: trend labels worked by hand, blind to the future, and readable by the
regime rung."""

from __future__ import annotations

import ast
import random
import re
import tomllib
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from test_lab_rung import FREE, line_of

from desk.store import Bar
from lab import rung_regimes, weather
from lab.cell import Cell, Key, Trade
from lab.rung import Answer, Priced

START = date(2024, 1, 1)
KEY = Key(Cell("breakout_20_10", line_of("VUSA"), START, START), "tape", "data")


def _bars(*closes: int) -> list[Bar]:
    return [
        Bar(START + timedelta(days=n), Decimal(c), Decimal(c), Decimal(c), Decimal(c), 1)
        for n, c in enumerate(closes)
    ]


def test_labels_are_the_hand_worked_ones_and_future_blind(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(weather, "WINDOW", 3)
    closes = (10, 11, 12, 9, 9, 10, 20, 5)
    #: means of the last three closes: 11, 10.67, 10, 9.33, 13, 11.67; the close against it
    by_hand = ["warming", "warming", "up", "down", "down", "up", "up", "down"]
    labels = weather.trend(_bars(*closes))
    assert list(labels.values()) == by_hand
    for t in range(len(closes)):
        assert weather.trend(_bars(*closes[: t + 1])) == dict(list(labels.items())[: t + 1])
    assert list(labels)[0] == START and set(by_hand) == {"up", "down", "warming"}
    with pytest.raises(ValueError, match="oldest first"):
        weather.trend(_bars(1, 2, 3)[::-1])


def test_chop_labels_are_the_hand_worked_ones_and_future_blind(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(weather, "CHOP_WINDOW", 3)
    monkeypatch.setattr(weather, "CHOP_LIMIT", Decimal("0.5"))
    closes = (10, 11, 10, 11, 12, 13, 12)
    #: net move over the last three moves against the path travelled: 1/3, 1/3, 3/3, 1/3
    by_hand = ["warming", "warming", "warming", "choppy", "choppy", "trending", "choppy"]
    labels = weather.chop(_bars(*closes))
    assert list(labels.values()) == by_hand
    assert list(weather.chop(_bars(*closes[:5])).values()) == by_hand[:5]
    # a straight fall gets somewhere; a flat line does not; exactly the limit is trending
    last = [list(weather.chop(_bars(*c)).values())[-1] for c in ((13, 12, 11, 10), (9, 9, 9, 9))]
    assert last == ["trending", "choppy"]
    assert list(weather.chop(_bars(10, 13, 11, 11)).values())[-1] == "choppy"
    assert list(weather.chop(_bars(10, 13, 12, 12)).values())[-1] == "trending"
    with pytest.raises(ValueError, match="oldest first"):
        weather.chop(_bars(1, 2, 3, 4)[::-1])


def test_every_regime_and_weather_module_is_read_by_the_ladder() -> None:
    lab = Path(weather.__file__).parent
    named = {p.stem for p in lab.glob("*.py") if "regime" in p.stem or "weather" in p.stem}
    read = {
        node.module.removeprefix("lab.") if node.module != "lab" else alias.name
        for p in lab.glob("*.py")
        for node in ast.walk(ast.parse(p.read_text(encoding="utf-8")))
        if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("lab")
        for alias in node.names
        if p.stem not in (node.module.removeprefix("lab."), alias.name)
    }
    assert sorted(named - read) == []


def _gains(rng: random.Random) -> list[Priced]:
    """Eighty trades of a steady gain: forty bought before START, forty from it."""
    out = []
    for n in range(80):
        bought = START - timedelta(40 - n) if n < 40 else START + timedelta(n)
        days = (bought, bought)
        out.append(
            Priced(
                Trade(*days),
                1,
                Decimal(1),
                1 + Decimal(str(rng.gauss(0.01, 0.01))),
                FREE,
                days,
                None,
            )
        )
    return out


def test_the_weather_cuts_trades_by_the_trend_state_they_were_bought_in() -> None:
    rng = random.Random(3)  # noqa: S311 - a repeatable test sample, not a secret
    priced = _gains(rng)
    labels = {p.trade.bought: ("up" if p.trade.bought < START else "down") for p in priced}
    both = rung_regimes.by_weather(KEY, priced, labels)
    assert (len(both.up.trades), len(both.down.trades)) == (40, 40) and both.up.key != both.down.key
    assert both.answer is min(both.up.answer, both.down.answer)
    warming = {day: "warming" for day in labels}
    assert rung_regimes.by_weather(KEY, priced, warming).answer is Answer.THIN
    with pytest.raises(KeyError):
        rung_regimes.by_weather(KEY, priced, {})


def test_volatility_labels_are_the_hand_worked_ones_and_future_blind(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(weather, "VOL_WINDOW", 2)
    monkeypatch.setattr(weather, "VOL_RANK", 2)
    closes = (100, 100, 100, 100, 110, 100, 100, 100)
    #: deviations of two returns from day 2: 0, 0, 5%, 9.5%, 4.5%, 0, each against the 2 before
    by_hand = ["warming"] * 4 + ["stormy", "stormy", "calm", "calm"]
    labels = weather.volatility(_bars(*closes))
    assert list(labels.values()) == by_hand
    for t in range(len(closes)):
        assert weather.volatility(_bars(*closes[: t + 1])) == dict(list(labels.items())[: t + 1])


def test_drawdown_labels_are_the_hand_worked_ones_and_future_blind(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(weather, "DD_WINDOW", 3)
    monkeypatch.setattr(weather, "DD_LIMIT", Decimal("0.1"))
    closes = (10, 12, 11, 10, 9, 12, 12, 10)
    #: each close against the high of the last three: 11/12, 10/12, 9/11, 12/12, 12/12, 10/12
    by_hand = ["warming"] * 2 + ["shallow", "deep", "deep", "shallow", "shallow", "deep"]
    labels = weather.drawdown(_bars(*closes))
    assert list(labels.values()) == by_hand
    for t in range(len(closes)):
        assert weather.drawdown(_bars(*closes[: t + 1])) == dict(list(labels.items())[: t + 1])


def test_breadth_is_the_share_of_lines_up_and_future_blind(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(weather, "WINDOW", 2)
    lines = {"a": (10, 12, 14, 8, 8), "b": (10, 9, 8, 9, 10), "c": (5, 6, 5, 4, 3)}
    #: up/down per line from day 1: a up up down down; b down down up up; c up down down down
    by_hand = ["warming", "broad", "narrow", "narrow", "narrow"]
    labels = weather.breadth({k: _bars(*v) for k, v in lines.items()})
    assert list(labels.values()) == by_hand
    for t in range(5):
        cut = {k: _bars(*v[: t + 1]) for k, v in lines.items()}
        assert weather.breadth(cut) == dict(list(labels.items())[: t + 1])


def test_a_joined_layer_moves_its_bad_days_out_of_up_and_stays_future_blind(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(weather, "WINDOW", 3)
    monkeypatch.setattr(weather, "VOL_WINDOW", 2)
    monkeypatch.setattr(weather, "VOL_RANK", 2)
    bars = _bars(100, 100, 100, 100, 110, 100, 100, 100, 101, 102)
    assert weather.named(bars) == weather.trend(bars)  # JOINED empty: today's names exactly
    monkeypatch.setattr(weather, "JOINED", ("volatility",))
    joined = weather.named(bars)
    stormy = [d for d, v in weather.volatility(bars).items() if v == weather.STORMY]
    assert stormy and all(weather.trend(bars)[d] == "up" for d in stormy[:1])
    assert all(joined[d] != "up" for d in stormy) and joined != weather.trend(bars)
    for t in range(len(bars)):
        assert weather.named(bars[: t + 1]) == dict(list(joined.items())[: t + 1])


def test_every_module_a_rungs_module_names_exists() -> None:
    root = Path(__file__).parents[2]
    lane = tomllib.loads((root / "manifest" / "rungs.toml").read_text("utf-8"))["modules"]
    named = {
        (module, path)
        for module in lane
        for path in re.findall(r"(?:lab|desk)/\w+\.py", (root / module).read_text("utf-8"))
    }
    assert {(m, p) for m, p in named if not (root / p).is_file()} == set()


def test_a_rule_judged_in_a_changed_weather_is_a_new_trial() -> None:
    """A rule's weather added or changed after a judgement raises the set's trial count."""
    from lab import ladder_set_simple

    rule = "triple_ema_stack"
    assert ladder_set_simple.WEATHER[rule] == weather.UP
    assert ladder_set_simple.looks([(rule, None), (rule, None)]) == 1
    assert ladder_set_simple.looks([(rule, None), (rule, "up"), (rule, "down")]) == 3


def test_a_trade_is_named_by_the_us_open_phase_on_new_yorks_own_clock_and_a_london_line_never_is() -> (  # noqa: E501
    None
):
    london = ZoneInfo("Europe/London")
    ordinary = datetime(2024, 1, 10, 14, 35, tzinfo=london)  # both clocks on winter time
    changed = datetime(2024, 3, 12, 14, 35, tzinfo=london)  # US on summer time, UK not yet
    early = datetime(2024, 3, 12, 13, 31, tzinfo=london)
    before = datetime(2024, 3, 12, 9, 0, tzinfo=london)
    assert weather.us_phase("US", ordinary) == "storm"
    assert weather.us_phase("US", changed) == "after"
    assert weather.us_phase("US", early) == "storm"
    assert weather.us_phase("US", before.astimezone(UTC)) == "london-alone"
    assert weather.us_phase("US", datetime(2024, 1, 15, 14, 35, tzinfo=london)) is None  # MLK
    assert weather.us_phase("LSE", ordinary) is None
