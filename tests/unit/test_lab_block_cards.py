"""Known answers for the parts the one-fund cards need: each card's own made-up test, given to the
spec book's own door as a row, and every number of every row pinned by a case."""

import random
from collections.abc import Iterator, Mapping
from copy import deepcopy
from datetime import date, timedelta
from decimal import Decimal
from statistics import fmean
from typing import Any

import pytest

from desk.store import Bar
from lab import blocks
from lab.block_cards import CARD_BLOCKS
from lab.spec import Spec, SpecRule


@pytest.fixture(autouse=True)
def _named(monkeypatch: pytest.MonkeyPatch) -> None:
    """The parts as the spec book will name them, once the wiring job adds them to its list."""
    for name, spot in CARD_BLOCKS.items():
        monkeypatch.setitem(blocks.BLOCKS, name, spot)


def _case(closes: list[float], bought: int | None, held: int) -> dict[str, Any]:
    """Bars 0.3 either side of their closes; bought at one close, sold `held` closes later."""
    bars = [[round(c + 0.3, 2), round(c - 0.3, 2), c] for c in closes]
    wants = [int(bought is not None and 0 <= n - bought < held) for n in range(len(bars))]
    return {"bars": bars, "wants": wants}


def _row(name: str, params: dict[str, Any], cases: list[dict[str, Any]]) -> dict[str, Any]:
    """A one-fund row: in on the part, out after its days, above an average when it names one."""
    above = "close_above_average" if "filter" in params else "no_filter"
    places = {"entry": name, "exit": "no_exit", "stop": "time_stop", "filter": above}
    return {"name": "card", "source": "its card", "params": params, "cases": cases, **places}


def _low(bars: dict[str, Any], day: int, low: float) -> dict[str, Any]:
    """The case with one bar's low as the card writes it."""
    bars["bars"][day][1] = low
    return bars


def _outside() -> dict[str, Any]:
    """g2148: the card's bars, its control, and one outside day alone."""
    days = [[100, 98, 99], [101, 97, 100], [102, 96, 101]]
    later = [[103, 100, 102], [104, 101, 103], [105, 102, 104], [106, 103, 105]]
    cases = [
        {"bars": days + later, "wants": [0, 0, 1, 1, 1, 1, 0]},
        {"bars": [*days[:2], [101, 96, 101]], "wants": [0, 0, 0]},
        {"bars": [*days[:2], [102, 97, 101]], "wants": [0, 0, 0]},
    ]
    return _row("outside_run", {"entry": {"n": 2}, "stop": {"n": 4}}, cases)


RISE = [100.0 + n for n in range(20)]  #: the card's D1 to D20: no five-day closing low anywhere


def _quiet(gap: int) -> list[float]:
    """A close at a five-day low, then `gap` sessions later another, above the ten-day average."""
    climb = [110.0 + 2 * n for n in range(gap - 1)]
    return [*RISE[:15], 105.0, *climb, climb[-1] - 7]


def _fresh(held: int, params: dict[str, Any], cases: list[dict[str, Any]]) -> dict[str, Any]:
    """A row on the five-day low first made in ten days."""
    return _row("fresh_low", {"entry": {"n": 5, "quiet": 10}, "stop": {"n": held}, **params}, cases)


def _fresh_above() -> dict[str, Any]:
    """g2151: the card's bars, its control at the average, and what pins the 5 and the 10."""
    after = [116.0 + n for n in range(6)]
    cases = [
        _case([*RISE, 115.5, *after], 20, 5),
        _case([*RISE, 115.0], None, 5),
        _case([*RISE, 116.5], None, 5),
        _case(_quiet(10), None, 5),
        _case(_quiet(11), 26, 5),
    ]
    return _fresh(5, {"filter": {"n": 10}}, cases)


def _fresh_alone() -> dict[str, Any]:
    """g2152: the card's bars, the second low inside the trade ignored; a low 10 days before stops
    a buy, one 11 days before does not."""
    cases = [
        _case([*RISE, 115.0, 114.0, 116.0, 117.0], 20, 2),
        _case([*RISE, 116.5], None, 2),
        _case(_quiet(10), None, 2),
        _case(_quiet(11), 26, 2),
    ]
    for case in cases[2:]:
        case["wants"][15:17] = [1, 1]  # the first low is a trade too, with no average asked
    return _fresh(2, {}, cases)


def _spiked(closes: list[float], day: int, to: float) -> list[float]:
    """The closes with one made `to`, which moves an average that reaches it and nothing else."""
    return [*closes[:day], to, *closes[day + 1 :]]


def _turns() -> dict[str, Any]:
    """g2156: 200 rising closes, a 20-day closing low, a lower low that closes up; its control."""
    rise = [round(100 + n / 10, 1) for n in range(200)]
    after = [117.5 + n / 10 for n in range(7)]
    good, dip = [*rise, 117.0, 117.4], [*rise, 117.0, 116.9]
    cases = [
        _low(_case([*good, *after], 201, 6), 201, 116.0),
        _low(_case(dip, None, 6), 201, 116.0),
        _low(_case(good, None, 6), 201, 116.7),
        _low(_case(_spiked(good, 181, 116.8), None, 6), 201, 116.0),
        _low(_case(_spiked(good, 180, 116.8), 201, 6), 201, 116.0),
        _low(_case(_spiked(good, 2, 9000.0), None, 6), 201, 116.0),
        _low(_case(_spiked(good, 1, 9000.0), 201, 6), 201, 116.0),
    ]
    for case in cases:
        case["bars"][200][:2] = [117.6, 116.7]
    params = {"entry": {"n": 20}, "stop": {"n": 6}, "filter": {"n": 200}}
    return _row("low_turns_up", params, cases)


def _new_high() -> dict[str, Any]:
    """g2067: the card's four days, its two controls, and what pins the 4."""

    def days(low: float, close: float, before: tuple[float, ...] = ()) -> list[list[float]]:
        first = [[110.0, n, n + 0.1] for n in before]
        three = [[110.0, 99.0, 100.0], [110.0, 99.2, 100.4], [110.0, 99.1, 100.2]]
        return [*first, *three, [110.0, low, close]]

    after = [[110.0, 99.5, 100.0]] * 5
    cases = [
        {"bars": days(98.5, 100.6) + after, "wants": [0, 0, 0, 1, 1, 1, 1, 1, 0]},
        {"bars": days(98.5, 100.3), "wants": [0] * 4},
        {"bars": days(99.05, 100.6), "wants": [0] * 4},
        {"bars": days(98.5, 100.6, (90.0,)), "wants": [0, 0, 0, 0, 1]},
    ]
    return _row("low_then_high", {"entry": {"n": 4}, "stop": {"n": 5}}, cases)


def _after_rise() -> dict[str, Any]:
    """g2147: five closes up to a 50-day closing high, then a down day; the card's controls."""
    flat, up = [100.0] * 250, [101.0, 102.0, 103.0, 104.0, 105.0]
    good = [*flat, *up, 104.5]
    cases = [
        _case([*good, *[104.6] * 11], 255, 10),
        _case([*flat, *up[1:], 104.5], None, 10),
        _case(_spiked(good, 205, 110.0), None, 10),
        _case(_spiked(good, 204, 110.0), 255, 10),
        _case([*flat, *up, 90.0], None, 10),
        _case(_spiked(good, 56, 9000.0), None, 10),
        _case(_spiked(good, 55, 9000.0), 255, 10),
    ]
    params = {"entry": {"n": 50, "run": 5}, "stop": {"n": 10}, "filter": {"n": 200}}
    return _row("down_after_rise", params, cases)


def _pair(entry: str, leave: str, params: dict[str, Any], *cases: Any) -> dict[str, Any]:
    """A row in on one part and out on another, its cases closes and the days held as digits."""
    made = [{"bars": [[c, c, c] for c in case], "wants": [*map(int, held)]} for case, held in cases]
    row = _row(entry, params, made)
    return row | {"exit": leave, "stop": "no_stop"}


def _channel() -> dict[str, Any]:
    """g74: the card's two cases at its own length of 3, then what pins the 3 each way."""
    return _pair(
        "close_at_channel_low",
        "close_at_channel_high",
        {"entry": {"n": 3}, "exit": {"n": 3}},
        ([10, 11, 12, 10, 11, 12.5], "000110"),
        ([10, 10, 10, 10, 10], "00000"),
        ([10, 10, 10, 9], "0000"),  # its step 2: U = D, do nothing, however far the close is
        ([12, 13, 11, 10, 10, 10, 12, 12], "00011110"),  # held, U = D on day 7 alone: no sale
        ([10, 12, 13, 11], "0000"),
        ([20, 12, 13, 11, 13], "00010"),
        ([12, 13, 11, 10, 12], "00011"),
    )


def _three_averages() -> dict[str, Any]:
    """g72: the card's case at its own lengths of 1, 2 and 3, long only; then a dear close four
    back, which the slow average must not see, and a dip under the middle average alone."""
    return _pair(
        "averages_stacked",
        "average_not_over",
        {"entry": {"n": 1, "middle": 2, "slow": 3}, "exit": {"n": 1, "slow": 2}},
        ([10, 10, 10, 11, 12, 11, 9, 8], "00011000"),
        ([20, 10, 10, 11], "0001"),
        ([10, 10, 10, 11, 13, 12.5], "000110"),
    )


ROWS = {
    "g74": _channel,
    "g72": _three_averages,
    "g2148": _outside,
    "g2151": _fresh_above,
    "g2152": _fresh_alone,
    "g2156": _turns,
    "g2067": _new_high,
    "g2147": _after_rise,
}


def _moved(row: Mapping[str, Any]) -> Iterator[tuple[str, dict[str, Any]]]:
    """The row with each of its numbers one step down, then one up, in turn."""
    for place, settings in row["params"].items():
        for name in settings:
            for step in (-1, 1):
                other = deepcopy(dict(row))
                other["params"][place][name] += step
                yield f"{place} {name} {step:+}", other


@pytest.mark.parametrize("card", ROWS)
def test_a_card_passes_its_own_made_up_test_and_no_number_of_it_can_move(card: str) -> None:
    """The row is made only because the card's bars give the card's answer, and is refused with any
    of its numbers a step away, so no setting is there unproved."""
    row = ROWS[card]()
    assert Spec.parse(row).entry in CARD_BLOCKS
    for what, other in _moved(row):
        with pytest.raises(ValueError, match=r"gives|outside|each longer"):
            assert not Spec.parse(other), f"{card} stands with {what}"


Shape = tuple[float, float, float]  #: a day's high, low and close


def _days(closes: list[float], beyond: float) -> list[Shape]:
    """The house cards' bars: open at the close before, high and low `beyond` the outer two."""
    pairs = zip([closes[0], *closes], closes, strict=False)
    return [(max(o, c) + beyond, min(o, c) - beyond, c) for o, c in pairs]


def _signals(row: Mapping[str, Any], days: list[Shape]) -> list[int]:
    """The days, the first being 1, whose closes the row buys or sells on."""
    rule, holding, turned = SpecRule(Spec.parse(row)), False, []
    for n, (high, low, close) in enumerate(days, 1):
        top, foot, last = (Decimal(str(x)) for x in (high, low, close))
        now = rule.step(Bar(date(2020, 1, 1) + timedelta(n), last, top, foot, last, 1000), holding)
        turned += [n] if now != holding else []
        holding = now
    return turned


def _house(
    entry: str, leave: str, numbers: dict[str, int], out: dict[str, int], late: int
) -> dict[str, Any]:
    """A house row, bought from its bar `late` on."""
    case = {"bars": [[1, 1, 1]], "wants": [0]}
    params = {"entry": numbers, "exit": out, "filter": {"n": late}}
    parts = {"exit": leave, "stop": "no_stop", "filter": "bar_or_later"}
    return _row(entry, params, [case]) | parts


def _cci_row(n: int = 20, level: int = 100, ema: int = 100, late: int = 121) -> dict[str, Any]:
    """g411, both of its filters asked."""
    row = _house("house_cci_over", "house_cci_under_zero", {"n": n, "level": level}, {"n": n}, late)
    del row["filter"], row["params"]["filter"]
    row["params"]["filters"] = [{"n": late}, {"n": ema}]
    return row | {"filters": ["bar_or_later", "close_over_house_ema"]}


def _turn_row(n: int = 10, mult: int = 3, late: int = 121) -> dict[str, Any]:
    """g368."""
    numbers = {"n": n, "mult": mult}
    return _house("house_supertrend_up", "house_supertrend_down", numbers, numbers, late)


CCI_UP = [101.0, 102, 103, 104, 104, 104, 100, 99]
TURN = [96.0, 92, 90, 90, 90, 94, 98, 102, 106]
TURN_BACK = [104.0, 100, 96, 94, 92]


def test_the_house_cci_card_passes_its_own_test_and_waits_for_bar_121() -> None:
    """g411's two cases. On the second its CCI only reaches -20, so a steeper rise that does cross
    +100 under the average is ours; then a cross at bar 121 is bought and one at 120 never is."""
    assert _signals(_cci_row(), _days([100.0] * 130 + CCI_UP, 0)) == [131, 138]
    falling = [200 - 0.5 * n for n in range(130)]
    assert _signals(_cci_row(), _days([*falling, 137.0, 139.0], 0)) == []
    assert _signals(_cci_row(), _days([*falling, 145.0, 150.0], 0)) == []
    assert _signals(_cci_row(ema=2), _days([*falling, 145.0, 150.0], 0)) == [132]
    assert _signals(_cci_row(), _days([100.0] * 120 + CCI_UP, 0)) == [121, 128]
    assert _signals(_cci_row(), _days([100.0] * 119 + CCI_UP, 0)) == []


def test_the_house_supertrend_card_passes_its_own_test_and_never_buys_an_early_turn_late() -> None:
    """g368's two cases, then its turn at bar 121 and at bar 120."""
    assert _signals(_turn_row(), _days([100.0] * 130 + TURN + TURN_BACK, 1)) == [138, 144]
    assert _signals(_turn_row(), _days([100.0] * 30 + TURN + [106.0] * 90, 1)) == []
    assert _signals(_turn_row(), _days([100.0] * 113 + TURN + TURN_BACK, 1)) == [121, 127]
    assert _signals(_turn_row(), _days([100.0] * 112 + TURN + TURN_BACK, 1)) == []


def _walk(seed: int) -> list[Shape]:
    """900 made-up days."""
    dice, closes = random.Random(seed), [100.0]  # noqa: S311 - made-up prices
    for _ in range(899):
        closes.append(round(closes[-1] * (1 + dice.gauss(0, 0.012)), 2))
    return _days(closes, 0.5)


def _held(buys: list[bool], sells: list[bool]) -> list[int]:
    """The days a trade opens or closes on, one trade at a time, none opened before bar 121."""
    turned: list[int] = []
    for n, (buy, sell) in enumerate(zip(buys, sells, strict=True), 1):
        if sell if len(turned) % 2 else buy and n >= 121:
            turned.append(n)
    return turned


def _cci_by_the_card(days: list[Shape]) -> list[int]:
    """g411's steps 0 to 2 done the long way: whole windows cut afresh for every day."""
    typical = [sum(day) / 3 for day in days]
    mean = {n: fmean(typical[n - 19 : n + 1]) for n in range(19, len(days))}
    cci, ema = [0.0] * len(days), [days[0][2]]
    for n in range(38, len(days)):
        spread = fmean(abs(typical[k] - mean[k]) for k in range(n - 19, n + 1))
        cci[n] = (typical[n] - mean[n]) / (0.015 * spread)
    for _, _, close in days[1:]:
        ema.append(ema[-1] * 99 / 101 + close * 2 / 101)
    was = [0.0, *cci]
    buys = [
        c > 100 and w <= 100 and day[2] > e
        for c, w, day, e in zip(cci, was, days, ema, strict=False)
    ]
    return _held(buys, [c < 0 and w >= 0 for c, w in zip(cci, was, strict=False)])


def _lines_by_the_card(days: list[Shape]) -> list[float]:
    """g368's steps 0 to 2 done apart from the engine: the line on each day from day 2."""
    ranges = [days[0][0] - days[0][1]]
    for (high, low, _), (_, _, last) in zip(days[1:], days, strict=False):
        ranges.append(max(high - low, abs(high - last), abs(low - last)))
    atr, up, lines = ranges[0], True, [float("nan")]
    for (high, low, close), spread in zip(days[1:], ranges[1:], strict=True):
        atr = 0.9 * atr + 0.1 * spread
        under, over = (high + low) / 2 - 3 * atr, (high + low) / 2 + 3 * atr
        kept = lines[-1] if len(lines) > 1 else (under if up else over)
        line = max(under, kept) if up else min(over, kept)
        if close < line if up else close > line:
            up = not up
            line = under if up else over
        lines.append(line)
    return lines


def _turns_by_the_card(days: list[Shape]) -> list[int]:
    """g368's steps 3 to 5 on those lines."""
    gaps = [day[2] - line for day, line in zip(days, _lines_by_the_card(days), strict=True)]
    was = [float("nan"), *gaps]
    return _held(
        [g > 0 and w <= 0 for g, w in zip(gaps, was, strict=False)],
        [g < 0 and w >= 0 for g, w in zip(gaps, was, strict=False)],
    )


def test_the_house_rules_trade_the_days_their_cards_steps_give_and_no_other_numbers_do() -> None:
    """On made-up walks, against the steps worked the long way; that way first gives g368's own two
    printed levels, 98.15 and 93.42."""
    lines = _lines_by_the_card(_days([100.0] * 130 + TURN + TURN_BACK, 1))
    assert (round(lines[136], 2), round(lines[142], 2)) == (98.15, 93.42)
    for seed in range(3):
        days = _walk(seed)
        for row, by_the_card in ((_cci_row, _cci_by_the_card), (_turn_row, _turns_by_the_card)):
            assert len(wanted := by_the_card(days)) > 6
            assert _signals(row(), days) == wanted
    days = _walk(0)
    for near in (_cci_row(n=19), _cci_row(n=21), _cci_row(level=90), _cci_row(level=110)):
        assert _signals(near, days) != _cci_by_the_card(days)
    for near in (_turn_row(n=9), _turn_row(n=11), _turn_row(mult=2), _turn_row(mult=4)):
        assert _signals(near, days) != _turns_by_the_card(days)


def test_a_bar_counts_from_the_first_shown_and_a_close_on_its_average_is_not_under_it() -> None:
    """The two filters by themselves: from bar 3 on, and strictly under the mean of three closes."""
    late = _row("every_close", {"stop": {"n": 9}}, [_case([10.0] * 5, 2, 9)])
    late["params"]["filter"] = {"n": 3}
    assert Spec.parse(late | {"filter": "bar_or_later"}).filter == "bar_or_later"
    under = _row("every_close", {"stop": {"n": 9}}, [_case([10.0, 10.0, 10.0, 9.0], 3, 9)])
    under["params"]["filter"] = {"n": 3}
    assert Spec.parse(under | {"filter": "close_under_average"}).filter == "close_under_average"


def _squeezed(odd: float, even: float, *after: float) -> list[Shape]:
    """T5-7's sessions: 1 to 140 at `odd` and `even`, 141 to 162 at 99 and 101, then as given, each
    low 0.2 under its close."""
    closes = [odd if n % 2 else even for n in range(1, 141)]
    closes += [99.0 if n % 2 else 101.0 for n in range(141, 163)] + list(after)
    return [(close, round(close - 0.2, 2), close) for close in closes]


def test_our_squeeze_breakout_passes_its_cards_four_cases_and_no_number_of_it_can_move() -> None:
    """T5-7. A: bought on session 165's close, three after the last Squeeze; 168's low of 97.50 is
    over the band, 169's of 96.00 touches it though the close is not under it. B: ten sessions after
    the last Squeeze, nothing. C: a width 1.1% over the lowest is still a Squeeze. D: the 3% is of
    the range the widths made, not of the lowest. Then what pins each number."""
    numbers = {"n": 20, "look": 125, "pct": 3, "ago": 5}
    case = {"bars": [[1, 1, 1]], "wants": [0]}
    row = _row("squeeze_breakout", {"entry": numbers, "exit": {"n": 20}}, [case])
    row |= {"exit": "low_touches_band", "stop": "no_stop", "filter": "no_filter"}
    flips = [99.0 if n % 2 else 101.0 for n in range(164, 172)]
    first = _squeezed(98, 102, 98.1, 101, 104, 105, 106, 100, 98)
    first[167], first[168] = (100, 97.5, 100), (98, 96, 98)
    flat = [(100.0, 100.0, 100.0)]
    late = [(100, 98.09, 100), (100, 98.05, 100)]
    spike = [(60.0, 60.0, 60.0), *flat * 18, (101.43, 101.43, 101.43), *flat, (110, 110, 110)]
    cases: list[tuple[list[Shape], list[int]]] = [
        (first, [165, 169]),
        (_squeezed(98, 102, 98.1, *flips, 104), []),
        (_squeezed(98, 102, 98.8, *flips, 104), [172]),
        (_squeezed(96, 104, 98.1, *flips, 104), [172]),
        ([*flat * 143, (105, 105, 105)], []),
        ([*flat * 144, (105, 105, 105), *late], [145, 147]),
        ([*flat * 150, (95, 95, 95), *flat * 3, (110, 110, 110)], []),
        ([*flat * 150, (95, 95, 95), *flat * 2, (110, 110, 110)], [154]),
        ([*flat * 150, *spike], []),
    ]
    assert [_signals(row, days) for days, _ in cases] == [wanted for _, wanted in cases]
    for what, other in _moved(row):
        said = [_signals(other, days) for days, _ in cases]
        assert said != [wanted for _, wanted in cases], f"it stands with {what}"
