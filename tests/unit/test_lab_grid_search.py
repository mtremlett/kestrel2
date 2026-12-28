"""One command searches a whole family of settings over one line and carries on where stopped."""

import importlib
import importlib.util
import pkgutil
import types
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from test_strategy import _walk

import lab
from desk.spans import Timed
from desk.store import Bar
from lab import (
    cell,
    grid,
    grid_ichimoku,
    grid_money_flow,
    grid_relvolume,
    grid_roc,
    grid_rsi_range,
    grid_sar,
    grid_search,
    grid_stoch_rsi,
    grid_volume,
    grid_zscore,
    history_bars,
)
from lab.presets import STOP_BLOCKS, Overlay

#: (fast, slow): a tiny list of the EMA cross, the family searched first.
SETTINGS = ((5, 21), (9, 21), (12, 50), (20, 100))
STOPS = 3  #: his three, each laid over every setting


def test_a_stopped_search_carried_on_equals_the_unbroken_one(tmp_path: Path) -> None:
    """`search(family, bars, settings, file)` keeps a row for each setting and stop in the
    file and gives back `rows`, every row the file holds, and `tried`, how many they are;
    `most` stops it after that many more settings, and the same call carries on."""
    bars = _walk(3, 800)
    assert bars[-1].day <= history_bars.SEALED_TO
    whole = grid_search.search("ema_cross", bars, SETTINGS, tmp_path / "whole")
    assert whole.tried == len(whole.rows) == len(SETTINGS) * STOPS

    file = tmp_path / "stopped"
    first = grid_search.search("ema_cross", bars, SETTINGS, file, most=2)
    assert first.tried == len(first.rows) == 2 * STOPS
    assert file.is_file()
    more = grid_search.search("ema_cross", bars, SETTINGS, file, most=1)
    assert more.tried == len(more.rows) == 3 * STOPS, "it started again, not carried on"
    assert list(more.rows)[: 2 * STOPS] == list(first.rows)
    done = grid_search.search("ema_cross", bars, SETTINGS, file)
    assert done.tried == whole.tried
    assert list(done.rows) == list(whole.rows)
    again = grid_search.search("ema_cross", bars, SETTINGS, file)
    assert (again.tried, list(again.rows)) == (whole.tried, list(whole.rows))

    sealed = replace(bars[-1], day=history_bars.SEALED_TO + timedelta(1))
    with pytest.raises(ValueError, match="seal"):
        grid_search.search("ema_cross", (*bars, sealed), SETTINGS, tmp_path / "sealed")


def test_a_row_buys_at_the_next_open_on_what_was_known_and_pays_its_costs(tmp_path: Path) -> None:
    """A row's `trades` are (bar bought, bar sold or None, price bought, price sold or None), and
    its `gain` is what a pound became, less one, after costs."""
    bars = _walk(3, 800)
    rows = grid_search.search("ema_cross", bars, SETTINGS[:1], tmp_path / "whole").rows
    closed = [trade for row in rows for trade in row.trades if trade[1] is not None]
    assert len(closed) >= 3
    for row in rows:
        gross = 1.0
        for bought, sold, paid, got in row.trades:
            assert float(paid) == float(bars[bought].open)
            assert (sold is None) == (got is None)
            if sold is not None and got is not None:
                assert sold > bought
                gross *= float(got) / float(paid)
        assert row.gain is not None and row.gain < gross - 1, "no cost was paid"
    entry = rows[0].trades[1][0]
    last = bars[entry]
    decided = grid_search.search("ema_cross", bars[:entry], SETTINGS[:1], tmp_path / "decided")
    assert [x[0] for x in decided.rows[0].trades] == [rows[0].trades[0][0]], "no open to buy at"
    for close in (last.low, last.high):  # the bar bought on may end anyhow: it was not known
        until = (*bars[:entry], replace(last, close=close))
        cut = grid_search.search("ema_cross", until, SETTINGS[:1], tmp_path / f"cut{close}").rows
        assert [x[0] for x in cut[0].trades] == [x[0] for x in rows[0].trades[:2]]
        assert float(cut[0].trades[1][2]) == float(last.open)


def _held(name: str, bars: tuple[Bar, ...], setting: tuple[int, ...]) -> grid.Bools:
    """The family's own rule, bare, after every bar, read from its own file."""
    p = grid.prices(bars)
    held: grid.Bools
    if name == "roc":
        held = grid_roc.held(p.close, [(setting[0], setting[1])])[0]
    elif name == "ichimoku":
        spans = [(setting[0], setting[1], setting[2])]
        held = grid_ichimoku.held(p.high, p.low, p.close, spans)[0]
    else:
        step, ceiling = (np.array([v / 100]) for v in setting)
        held = grid_sar.parabolic_long(p.high, p.low, p.close, step, ceiling)[:, 0]
    return held


def test_rate_of_change_ichimoku_and_sar_are_searched_under_his_stops_and_a_trail_sells_first(
    tmp_path: Path,
) -> None:
    """`search` takes "roc" (length, level), "ichimoku" (short, middle, long) and
    "parabolic_sar" (step and ceiling in hundredths): a buy only where the rule first turns in,
    held only while it stays in, under each of his three stops."""
    families = {"roc": ((20, 0), (10, 2)), "ichimoku": ((9, 26, 52),), "parabolic_sar": ((2, 20),)}
    missing = [name for name in families if name not in cell.FAMILIES]
    assert not missing, f"the search knows no family named {missing}"

    closes = [100 + n for n in range(60)] + [156 - 3 * n for n in range(40)] + [39] * 40
    half = Decimal("0.5")
    ridge = tuple(
        Bar(
            date(2015, 1, 5) + timedelta(n),
            Decimal(c),
            Decimal(c) + half,
            Decimal(c) - half,
            Decimal(c),
            1000,
        )
        for n, c in enumerate(closes)
    )
    bare = _held("roc", ridge, (20, 0))
    first_in = int(np.argmax(bare))
    bare_out = first_in + int(np.argmin(bare[first_in:]))
    rows = grid_search.search("roc", ridge, ((20, 0),), tmp_path / "ridge").rows
    trail = next(r for r in rows if r.stop == Overlay.SUPPORT_TRAIL.value)
    assert not trail.refused and trail.trades, "the trailing stop row made no trade"
    assert trail.trades[0][1] is not None and trail.trades[0][1] - 1 < bare_out, "no earlier sale"
    assert len(trail.trades) == 1, "it bought again while the bare rule merely stayed in"

    walk = _walk(3, 800)
    for name, settings in families.items():
        found = grid_search.search(name, walk, settings, tmp_path / name)
        assert found.tried == len(settings) * 3
        made = 0
        for row in found.rows:
            held = _held(name, walk, row.setting)
            for bought, sold, _, _ in row.trades:
                end = len(walk) if sold is None else sold - 1
                assert held[bought - 1 : end].all(), f"{name} {row.setting} {row.stop} held out"
                made += 1
        assert made, f"{name} made no trade"


def test_on_balance_volume_is_searched_under_his_stops_and_untrusted_volume_refused(
    tmp_path: Path,
) -> None:
    """`search` takes "obv" (length): a buy only where on-balance volume first stands above its
    average, held only while it stays above, under each of his three stops; a bar whose volume
    is below nothing refuses the line rather than guessing it."""
    assert "obv" in cell.FAMILIES, "the search knows no family named obv"
    walk = _walk(3, 800)
    settings = ((10,), (30,))
    close = np.array([float(b.close) for b in walk])
    volume = np.array([float(b.volume) for b in walk])
    found = grid_search.search("obv", walk, settings, tmp_path / "obv")
    assert found.tried == len(settings) * 3
    made = 0
    for row in found.rows:
        held = grid_volume.obv_held("XYZ", close, volume, [row.setting[0]])[0]
        for bought, sold, _, _ in row.trades:
            end = len(walk) if sold is None else sold - 1
            assert held[bought - 1 : end].all(), f"obv {row.setting} {row.stop} held out"
            made += 1
    assert made, "obv made no trade"
    bad = (*walk[:400], replace(walk[400], volume=-1), *walk[401:])
    with pytest.raises(ValueError, match="volume"):
        grid_search.search("obv", bad, settings, tmp_path / "bad")


def test_the_list_names_every_family_the_engine_answers_and_each_is_searched(
    tmp_path: Path,
) -> None:
    """`WHOLE_RANGES` names every family `cell.FAMILIES` answers and no other, none over
    100,000 settings; two families are each searched on one line under his three stops."""
    left_out = sorted(set(cell.FAMILIES) - set(grid_search.WHOLE_RANGES))
    assert not left_out, f"families the engine answers with no range in the list: {left_out}"
    unknown = sorted(set(grid_search.WHOLE_RANGES) - set(cell.FAMILIES))
    assert not unknown, f"listed families the engine does not answer: {unknown}"
    large = [n for n, r in grid_search.WHOLE_RANGES.items() if len(r) > 100_000]
    assert not large, f"listed whole though over 100,000 settings, not spaced: {large}"
    bars = _walk(3, 800)
    for name in ("ema_cross", "roc"):
        settings = grid_search.WHOLE_RANGES[name][:2]
        found = grid_search.search(name, bars, settings, tmp_path / name)
        assert found.tried == len(found.rows) == 2 * 3, f"{name} not searched under his stops"
        assert {row.setting for row in found.rows} == {tuple(s) for s in settings}


def test_four_mean_reversion_families_in_their_own_files_are_answered_ranged_and_searched(
    tmp_path: Path,
) -> None:
    """His z-score, RSI range, stochastic RSI and money flow mean reversions, each in its own
    file, are answered by the cell with his whole range listed; the cell's buy and stay equal
    the file's own (a bar it cannot call goes to the desk's engine), and each is searched."""
    whole = {
        "z_score_mean_revert": 101 * 21 * 4,  #: his two ways out and, for a plateau, two more
        "rsi_range_grid": 51 * 40 * 31,
    }
    for name, size in whole.items():
        assert name in cell.FAMILIES, f"{name}: the cell does not answer it"
        listed = len(grid_search.WHOLE_RANGES.get(name, ()))
        assert listed == size, f"{name}: {listed} settings listed, his range is {size}"
    bars = _walk(3, 800)
    p = grid.prices(bars)
    own = {
        "z_score_mean_revert": (
            (20, 15, 0),
            grid_zscore.family(p.close, [(20, Decimal("1.5"), Decimal(0))]),
        ),
        "rsi_range_grid": ((14, 30, 70), grid_rsi_range.family(p.close, [(14, 30, 70)])),
    }
    for name, (setting, (enter, stay, unsure)) in own.items():
        if unsure.any():
            with pytest.raises(grid.TooClose):
                cell.FAMILIES[name](p, [setting])
            continue
        got_enter, got_stay = cell.FAMILIES[name](p, [setting])
        assert np.array_equal(got_enter, enter), f"{name}: the cell buys where its file does not"
        assert np.array_equal(got_stay, stay), f"{name}: the cell stays where its file does not"
    for name in whole:
        settings = grid_search.WHOLE_RANGES[name][:2]
        found = grid_search.search(name, bars, settings, tmp_path / name)
        assert found.tried == len(found.rows) == 2 * 3, f"{name} not searched under his stops"


def test_every_grid_file_with_a_family_is_answered_by_the_cell_and_ranged(tmp_path: Path) -> None:
    """Each of the lab's grid files that holds a family is read by the cell; his RSI mean
    reversion, EMA pullback and reclaim, RSI momentum over an average and Bollinger band mean
    reversion are answered, listed at no more than 100,000 settings, and searched."""
    own = sorted(
        m.name
        for m in pkgutil.iter_modules(lab.__path__)
        if m.name.startswith("grid_")
        and callable(getattr(importlib.import_module(f"lab.{m.name}"), "family", None))
    )
    assert len(own) >= 8, f"the grid files holding a family went missing: {own}"
    unread = [m for m in own if not isinstance(getattr(cell, m, None), types.ModuleType)]
    assert not unread, f"grid files holding a family the cell does not answer: {unread}"
    bars = _walk(3, 800)
    for name in (
        "rsi_mean_revert",
        "ema_pullback_reclaim",
        "rsi_momentum_ema",
        "bbands_mean_revert",
    ):
        assert name in cell.FAMILIES, f"{name}: the cell does not answer it"
        listed = grid_search.WHOLE_RANGES.get(name, ())
        assert 0 < len(listed) <= 100_000, f"{name}: {len(listed)} settings listed"
        found = grid_search.search(name, bars, listed[:2], tmp_path / name)
        assert found.tried == len(found.rows) == 2 * 3, f"{name} not searched under his stops"


def test_heavy_volume_breakout_is_searched_under_his_stops_and_its_twin_file_is_gone(
    tmp_path: Path,
) -> None:
    """`search` takes "rel_volume_breakout" (volume length, multiple in tenths, high length):
    a buy only on the bar after one where the breakout fires, sold by his stops; a bar with
    volume below nothing refuses the line; one file answers the rule, not two."""
    assert "rel_volume_breakout" in cell.FAMILIES, "the search knows no heavy-volume breakout"
    listed = grid_search.WHOLE_RANGES.get("rel_volume_breakout", ())
    assert 0 < len(listed) <= 100_000, f"{len(listed)} settings listed"
    assert importlib.util.find_spec("lab.grid_relvol") is None, "two files answer one rule"
    walk = tuple(replace(b, volume=5000) if n % 25 == 0 else b for n, b in enumerate(_walk(3, 800)))
    settings = ((10, 15, 20), (20, 20, 40))
    high = np.array([float(b.high) for b in walk])
    close = np.array([float(b.close) for b in walk])
    volume = np.array([float(b.volume) for b in walk])
    found = grid_search.search("rel_volume_breakout", walk, settings, tmp_path / "rv")
    assert found.tried == len(settings) * 3
    made = 0
    for row in found.rows:
        n, tenths, h = row.setting
        fires = grid_relvolume.breakout_fires("XYZ", high, close, volume, [(n, tenths / 10, h)])[0]
        for bought, _, _, _ in row.trades:
            assert (
                bought >= 1 and fires[bought - 1]
            ), f"{row.setting} {row.stop} bought with no breakout"
            assert (
                volume[bought - 1] > 0
                and close[bought - 1] > high[bought - 1 - h : bought - 1].max()
            )
            made += 1
    assert made, "the heavy-volume breakout made no trade"
    bad = (*walk[:400], replace(walk[400], volume=-1), *walk[401:])
    with pytest.raises(ValueError, match="volume"):
        grid_search.search("rel_volume_breakout", bad, settings, tmp_path / "bad")


def test_stochastic_rsi_and_money_flow_are_searched_at_his_ranges_under_his_stops(
    tmp_path: Path,
) -> None:
    """`search` takes "stoch_rsi_revert" and "mfi_revert" (length, buy under, sell over), each
    listed whole at his ranges; a buy only where the family's own rule says buy, held only
    while it says stay, under each of his three stops; money flow refuses untrusted volume."""
    his = {
        "stoch_rsi_revert": ((10, 20, 30), (70, 80, 90)),
        "mfi_revert": ((20, 30, 40), (60, 70, 80)),
    }
    for name, (buys, sells) in his.items():
        assert name in cell.FAMILIES, f"the search knows no family named {name}"
        whole = tuple((n, b, s) for n in range(7, 22) for b in buys for s in sells)
        assert grid_search.WHOLE_RANGES[name] == whole, f"{name}: not listed whole at his range"
    walk = _walk(3, 800)
    high, low, close, volume = (
        np.array([float(getattr(b, f)) for b in walk]) for f in ("high", "low", "close", "volume")
    )
    rules: dict[str, Callable[[Any], Any]] = {
        "stoch_rsi_revert": lambda s: grid_stoch_rsi.family(close, [s]),
        "mfi_revert": lambda s: grid_money_flow.family(high, low, close, volume, [s], line="XYZ"),
    }
    settings = {
        "stoch_rsi_revert": ((7, 30, 70), (14, 20, 80)),
        "mfi_revert": ((7, 40, 60), (14, 30, 70)),
    }
    for name, rule in rules.items():
        found = grid_search.search(name, walk, settings[name], tmp_path / name)
        assert found.tried == len(settings[name]) * 3, f"{name}: not three rows a setting"
        made = 0
        for row in found.rows:
            if row.refused:
                continue
            enter, stay, _ = rule(row.setting)
            for bought, sold, _, _ in row.trades:
                assert enter[0][bought - 1], f"{name} {row.setting} {row.stop} bought unbidden"
                end = len(walk) if sold is None else sold - 1
                assert stay[0][bought:end].all(), f"{name} {row.setting} {row.stop} held out"
                made += 1
        assert made, f"{name} made no trade"
    bad = (*walk[:400], replace(walk[400], volume=-1), *walk[401:])
    with pytest.raises(ValueError, match="volume"):
        grid_search.search("mfi_revert", bad, settings["mfi_revert"], tmp_path / "bad")


def _hours() -> tuple[Timed, ...]:
    """504 made-up weekdays from January 2020 of seven hourly bars rising, falling by turns."""
    days: list[date] = []
    day = date(2020, 1, 6)
    while len(days) < 504:
        if day.weekday() < 5:
            days.append(day)
        day += timedelta(1)
    out: list[Timed] = []
    price = 10000
    for n, each in enumerate(days):
        for hour in range(7):
            price += (3 if (n // 126) % 2 == 0 else -2) + hour % 2
            close = Decimal(price) / 100
            start = datetime(each.year, each.month, each.day, 14 + hour, tzinfo=UTC)
            prices = (close - Decimal("0.01"), close + Decimal("0.05"), close - Decimal("0.05"))
            out.append(Timed("1h", start, *prices, close, 1000))
    return tuple(out)


def test_a_family_is_searched_on_hourly_bars_with_its_year_counted_in_days(
    tmp_path: Path,
) -> None:
    hours, hourly = _hours(), SETTINGS[:2]
    file = tmp_path / "ema_cross-LSE-VUSA-1h.jsonl"
    got = grid_search.search("ema_cross", hours, hourly, file)
    assert got.tried == 6 == len(got.rows)
    assert any(row.gain for row in got.rows), "no planted trade was sold"
    for row in got.rows:
        assert not row.refused and row.gain is not None and row.yearly is not None, row
        assert row.yearly == pytest.approx((1 + row.gain) ** (252 / 504) - 1), row
        each = grid_search.daily_gains(row.trades, hours)
        sharpe = each.mean() / each.std() * (252 * 7) ** 0.5 if each.std() else None
        assert row.sharpe == pytest.approx(sharpe), row
    assert grid_search.search("ema_cross", hours, hourly, file) == got

    after = history_bars.SEALED_TO + timedelta(1)
    last = hours[-1]
    late = Timed(
        "1h",
        datetime(after.year, after.month, after.day, 14, tzinfo=UTC),
        *(last.open, last.high, last.low, last.close, 1000),
    )
    with pytest.raises(ValueError, match=str(after)):
        grid_search.search("ema_cross", (*hours, late), hourly, tmp_path / "late.jsonl")


def test_his_supertrend_is_searched_at_his_whole_range_under_his_stops(tmp_path: Path) -> None:
    """His spec's SuperTrend, average true range 7 to 21 by 2.0, 2.5, 3.0 and 3.5 times (the
    multiple in tenths), is answered by the cell and walked by the search: at 10 and 3.0 times
    each of his stops trades as the desk's own Supertrend rule does under that stop."""
    assert "super_trend" in cell.FAMILIES, "the engine answers no SuperTrend family"
    his = tuple((n, m) for n in range(7, 22) for m in (20, 25, 30, 35))
    assert grid_search.WHOLE_RANGES.get("super_trend") == his
    bars = _walk(3, 800)
    p = grid.prices(bars)
    own = grid.RULES["supertrend_10_3"](p)
    expected = {s: grid.trades(grid.overlaid(own, p, s)) for s in STOP_BLOCKS}
    assert any(expected.values()), "the planted walk gave the desk's own rule no trade"
    assert cell.family("super_trend", bars, [(10, 30)]) == [expected]
    found = grid_search.search("super_trend", bars, ((10, 30), (14, 25)), tmp_path / "st")
    assert found.tried == len(found.rows) == 2 * len(STOP_BLOCKS)
