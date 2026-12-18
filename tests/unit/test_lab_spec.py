"""A spec as data: Spec.parse refuses each kind of bad row by name; a decimal parameter and a
filter are read. (Each catalogue row against its Python rule: test_lab_spec_blind.py.)"""

from __future__ import annotations

import copy
import sys
import tomllib
from datetime import date, time, timedelta
from decimal import Decimal
from pathlib import Path
from types import FrameType
from typing import Any

import pytest

from desk.store import Bar
from desk.strategy import Timeframe
from lab import block_oscillators, rulebook
from lab.spec import Holding, Reads, Spec, SpecRule, made, ratio_bars

CASE = {"bars": [[11, 9, 10]] * 3 + [[13, 11, 12], [10, 7, 8]], "wants": [0, 0, 0, 1, 0]}
ROW: dict[str, Any] = {
    "name": "donchian3",
    "entry": "highest_high",
    "exit": "lowest_low",
    "stop": "no_stop",
    "filter": "no_filter",
    "params": {"entry": {"n": 3}, "exit": {"n": 3}},
    "source": "Faith, Way of the Turtle",
    "cases": [CASE],
}


def _row(**change: Any) -> dict[str, Any]:
    return {**copy.deepcopy(ROW), **change}


def test_a_good_row_is_a_frozen_spec_holding_its_parameters() -> None:
    spec = Spec.parse(ROW)
    assert (spec.entry, spec.params["entry"]["n"]) == ("highest_high", 3)
    assert spec.holding is Holding.NEXT_OPEN, "a row naming no holding is filled at the next open"
    assert Spec.parse(_row(holding="overnight")).holding is Holding.OVERNIGHT
    with pytest.raises(AttributeError):
        spec.name = "x"  # type: ignore[misc]


@pytest.mark.parametrize(
    ("row", "why"),
    [
        (_row(entry="moon_phase"), "unknown block"),
        (_row(entry="lowest_low"), "is a exit, not a entry"),
        ({k: v for k, v in ROW.items() if k != "source"}, "missing"),
        (_row(colour="red"), "extra"),
        (_row(params={"entry": {"n": 3}}), "takes parameters"),
        (_row(params={"entry": {"n": 3, "m": 4}, "exit": {"n": 3}}), "takes parameters"),
        (_row(params={"entry": {"n": "3"}, "exit": {"n": 3}}), "not a whole number"),
        (_row(params={"entry": {"n": 3.5}, "exit": {"n": 3}}), "not a int"),
        (_row(params={"entry": {"n": True}, "exit": {"n": 3}}), "not a int"),
        (_row(params={"entry": {"n": 1}, "exit": {"n": 3}}), "outside"),
        (_row(params={"entry": {"n": 3}, "exit": {"n": 3}, "mood": {}}), "params are given"),
        (
            _row(stop="trailing_stop", params={**ROW["params"], "stop": {"pct": "x"}}),
            "not a number",
        ),
        (_row(stop="trailing_stop", params={**ROW["params"], "stop": {"pct": 99}}), "outside"),
        (_row(cases=[]), "no known-answer case"),
        (_row(cases=[{**CASE, "wants": [0, 0, 0, 0, 0]}]), "gives"),
        (_row(cases=[{"bars": [[1, 1, 1]], "wants": []}]), "one wish for each"),
        (_row(cases=[{"bars": [[1, 1]], "wants": [0]}]), "[high, low, close]"),
        (_row(source=" "), "a name and a source"),
        (_row(name="r[entry.n=3]"), "a variant's"),
        (_row(params={**ROW["params"], "size": {"n": 3}}), "params are given"),
        (_row(holding="weekly"), "holding 'weekly' is none of"),
    ],
)
def test_parse_refuses_each_bad_row_by_name(row: dict[str, Any], why: str) -> None:
    with pytest.raises(ValueError, match=why.replace("[", r"\[").replace("]", r"\]")):
        Spec.parse(row)


def test_a_decimal_parameter_is_read_from_text_and_the_stop_trails() -> None:
    row = _row(stop="trailing_stop", params={**ROW["params"], "stop": {"pct": "10"}})
    up, down = [[1, 1, 100]] * 3, [[1, 1, 110], [1, 1, 99]]
    row["cases"] = [{"bars": [*up, [12, 1, 101], *down], "wants": [0, 0, 0, 1, 1, 0]}]
    assert Spec.parse(row).params["stop"]["pct"] == Decimal(10)


def test_a_row_naming_a_size_is_refused_for_the_desks_one_sizer() -> None:
    """A trade's size has one home, the desk's sizer (`desk.orders.size`): a row naming its own
    is refused, so the lab never sizes a trade the desk could not place."""
    row = _row(size="volatility_size", params={**ROW["params"], "size": {"n": 2}})
    with pytest.raises(ValueError, match="the desk's sizer sizes every trade"):
        Spec.parse(row)


def test_the_desk_engine_steps_a_bar_without_rebuilding_its_state() -> None:
    """A bar calls each of the rule's five blocks' `see` once and nothing else: no table of the
    places, list of the filters or arithmetic built per bar (counted, never timed)."""
    row = _row(filters=["close_above_average", "no_filter"])
    del row["filter"]
    row["params"] = {**ROW["params"], "filters": [{"n": 2}, {}]}
    rule, calls, step = SpecRule(Spec.parse(row)), [], SpecRule.step.__code__

    def called(frame: FrameType, event: str, arg: Any) -> None:
        if event == "call" and frame.f_back is not None and frame.f_back.f_code is step:
            calls.append(frame.f_code.co_name)
        elif event == "c_call" and frame.f_code is step:
            calls.append(arg.__name__)

    for close in (10, 12):
        price = Decimal(close)
        bar = Bar(date(2020, 1, close), price, price, price, price, 1)
        sys.setprofile(called)
        rule.step(bar, holding=False)
        sys.setprofile(None)
    assert calls == (["see"] * 5 + ["__exit__"]) * 2  # the arithmetic left, never rebuilt


def test_an_rsi_rules_entry_and_exit_compute_one_rsi_per_bar(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """RSI_MOMENTUM_EMA's entry and exit read one 2-bar RSI: seen from the 3rd of 6 bars, it is
    made 4 times, never 8 (counted, never timed), and the rule keeps the blocks' known answers
    (test_lab_block_trend.py: over 60 on the 4th and 6th bars, back under on the 5th)."""
    made: list[object] = []

    class Counted(block_oscillators.RsiValue):
        __slots__ = ()

        def __init__(self, *value: Any) -> None:
            super().__init__(*value)
            made.append(self)

    closes = [10, 11, 10, 12, 9, 13]
    row = _row(entry="rsi_cross_over", exit="rsi_cross_under")
    row["params"] = {"entry": {"n": 2, "pct": 60}, "exit": {"n": 2, "pct": 60}}
    row["cases"] = [{"bars": [[c, c, c] for c in closes], "wants": [0, 0, 0, 1, 0, 1]}]
    monkeypatch.setattr(block_oscillators, "RsiValue", Counted)
    spec = Spec.parse(row)  # its one case stepped: the answers are kept
    assert len(made) == len(closes) - 2
    rule, one = SpecRule(spec), Decimal(1)
    rule._entry.see(Bar(date(2020, 1, 1), one, one, one, one, 1), holding=False)
    with pytest.raises(ValueError, match="out of step at 2020-01-02"):  # the exit missed a bar
        rule._entry.see(Bar(date(2020, 1, 2), one, one, one, one, 1), holding=False)


def test_the_filter_forbids_a_buy() -> None:
    row = _row(filter="close_above_average", params={**ROW["params"], "filter": {"n": 400}})
    row["cases"] = [CASE | {"wants": [0, 0, 0, 0, 0]}]
    Spec.parse(row)


def test_a_row_of_three_filters_buys_only_when_all_hold() -> None:
    names = ["close_above_average", "no_filter", "close_above_average"]
    given = [{"n": 2}, {}, {"n": 3}]
    row = {k: v for k, v in _row(filters=names).items() if k != "filter"}
    row["params"] = {**ROW["params"], "filters": given}
    assert Spec.parse(row).filters == (("no_filter", {}), ("close_above_average", {"n": 3}))
    row["params"]["filters"] = [*given[:2], {"n": 400}]  # the third alone forbids the buy
    row["cases"] = [CASE | {"wants": [0, 0, 0, 0, 0]}]
    Spec.parse(row)
    wrongs: list[tuple[dict[str, Any], str]] = [
        ({"filter": "no_filter"}, "filter or filters"),
        ({"filters": ["no_filter"] * 6}, "1 to 5"),
        ({"filters": ["no_filter"] * 2 + ["highest_high"]}, "is a entry, not a filter"),
        ({"params": {**row["params"], "filters": given[:2]}}, "one for each"),
    ]
    for wrong, why in wrongs:
        with pytest.raises(ValueError, match=why):
            Spec.parse(row | wrong)


def test_the_zweig_row_decides_on_ratio_bars_built_from_the_universe_breadth() -> None:
    days = [date(2020, 1, 1) + timedelta(n) for n in range(24)]
    counts = {day: (3, 7) if n < 20 else (9, 1) for n, day in enumerate(days)}
    bars = ratio_bars(counts)
    assert [b.close for b in bars[:1] + bars[-1:]] == [Decimal("0.3"), Decimal("0.9")]
    rule, holding, said = SpecRule(rulebook.specs()["zweig_breadth_thrust"]), False, []
    for bar in bars:
        holding = rule.step(bar, holding)
        said.append(holding)
    assert said.index(True) == 23  # the thrust buys on the fourth day of 0.9, as the row's case


def test_a_row_declares_the_bars_it_decides_on() -> None:
    """Mansfield reads its ratio to a named index line, Zweig the market's breadth, every
    other row its line's own prices; a ratio row naming no index, or an unknown one, is refused."""
    specs = rulebook.specs()
    assert (specs["mansfield_rs_momentum"].reads, specs["mansfield_rs_momentum"].index) == (
        Reads.RATIO,
        "SPY",
    )
    assert (specs["zweig_breadth_thrust"].reads, specs["zweig_breadth_thrust"].index) == (
        Reads.BREADTH,
        None,
    )
    rest = {n for n, s in specs.items() if (s.reads, s.index) == (Reads.OWN, None)}
    assert rest == set(specs) - {"mansfield_rs_momentum", "zweig_breadth_thrust"}
    for wrong, why in [
        ({"reads": "ratio"}, "names its index line"),
        ({"reads": "own", "index": "SPY"}, "names its index line"),
        ({"reads": "ratio", "index": "MOON"}, "no line"),
        ({"reads": "weekly"}, "reads 'weekly' is none of"),
    ]:
        with pytest.raises(ValueError, match=why):
            Spec.parse(_row(**wrong))


def test_a_row_naming_five_minute_bars_makes_a_rule_declaring_them() -> None:
    """A row says the bar it trades on: "5m" makes a rule declaring five-minute bars, a row
    naming none a daily rule (so the daily engine reads every row as before), "4h" is refused."""
    five, daily = made(Spec.parse(_row(span="5m"))), made(Spec.parse(ROW))
    assert (five.declared.bar, daily.declared.bar) == (Timeframe.FIVE_MINUTES, Timeframe.DAILY)
    assert (five.__module__, five.__name__) == (SpecRule.__module__, "SpecRule")
    one = Decimal(1)
    assert daily().step(Bar(date(2020, 1, 1), one, one, one, one, 1), False) is False
    with pytest.raises(ValueError, match="span '4h' is none of"):
        Spec.parse(_row(span="4h"))


def test_a_case_names_each_bars_clock_time_and_one_without_times_or_short_of_them_is_told() -> None:
    book = tomllib.loads((Path(__file__).parents[2] / "lab" / "catalogue.toml").read_text("utf-8"))
    row = dict(book["vwap_mean_revert"])
    timed = {"bars": [[12, 8, 9], [12, 10, 11]], "wants": [1, 0], "times": ["14:35", "14:40"]}
    spec = Spec.parse({"name": "vwap_mean_revert", **row, "cases": [timed]})
    assert spec.cases[0].times == (time(14, 35), time(14, 40))
    plain = Spec.parse({"name": "vwap_mean_revert", **row})
    assert all(case.times == () for case in plain.cases)
    short = {**timed, "times": ["14:35"]}
    with pytest.raises(ValueError, match="times"):
        Spec.parse({"name": "vwap_mean_revert", **row, "cases": [short]})


def test_a_spec_with_one_place_dropped_keeps_every_other_place_and_its_settings() -> None:
    book = tomllib.loads((Path(__file__).parents[2] / "lab" / "catalogue.toml").read_text("utf-8"))
    spec = Spec.parse({"name": "video_donchian_20", **book["video_donchian_20"]})
    for place, dull in (("filter", "no_filter"), ("stop", "no_stop"), ("exit", "no_exit")):
        dropped = spec.without(place)
        assert getattr(dropped, place) == dull and dropped.params[place] == {}
        for other in {"entry", "exit", "stop", "filter"} - {place}:
            assert getattr(dropped, other) == getattr(spec, other)
            assert dict(dropped.params[other]) == dict(spec.params[other])
        assert dropped.cases == () and "[" not in dropped.name and dropped.name != spec.name
    ranged = Spec.parse({"name": "donchian_fade_chop", **book["donchian_fade_chop"]})
    assert ("entry", "n") in ranged.ranges
    entry_dropped = ranged.without("entry")
    assert entry_dropped.entry == "every_close"
    assert not any(place == "entry" for place, _ in entry_dropped.ranges)
    assert ("exit", "n") in entry_dropped.ranges
    with pytest.raises(ValueError, match="no place"):
        spec.without("holding")
    stack = Spec.parse({"name": "triple_ema_stack", **book["triple_ema_stack"]})
    kept = stack.without("stop")
    assert kept.order == stack.order and not kept.ordered((20, 10, 30))
    assert kept.ordered((10, 20, 30)) and stack.without("filter").order == (
        (("exit", "a"), ("exit", "b")),
        (("exit", "b"), ("exit", "c")),
    )
    assert set(stack.without("filter").ranges) == {("exit", x) for x in "abc"}
