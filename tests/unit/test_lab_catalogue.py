"""Spec parity: every row of `lab/catalogue.toml` decides, on every day of every fixture series,
exactly as its Python rule in `desk/eponymous_*.py` while that file stands, and as its pinned
fingerprint always, so a twin can be deleted with its trades still held; every rule has a row."""

from __future__ import annotations

import hashlib
import random
import tomllib
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk.lines import LINES
from desk.store import Bar
from desk.strategy import Rule, Timeframe, _run
from lab import cell, ladder_epon, rulebook
from lab.blocks import BLOCKS
from lab.spec import Holding, Spec, SpecRule, ratio_bars

BOOK = tomllib.loads((Path(__file__).parents[2] / "lab" / "catalogue.toml").read_text("utf-8"))
RULES = rulebook.eponymous()


def _bars(seed: int, days: int = 1500, per: int = 1) -> tuple[Bar, ...]:
    """A seeded wandering line with trends and quiet spells, so buys and sells both occur; `per`
    bars a session (78 five-minute bars for a row on them, so a session anchor spans its day)."""
    rng, close, drift, made = random.Random(seed), 100.0, 0.0, []  # noqa: S311 - a test draw
    crowd = random.Random(seed + 99)  # noqa: S311 - a test draw: the volume, apart so prices stay
    for n in range(days):
        drift = rng.uniform(-0.01, 0.01) if n % 60 == 0 else drift
        close *= 1 + drift + rng.gauss(0, 0.01)
        top, bottom = close * (1 + rng.random() * 0.01), close * (1 - rng.random() * 0.01)
        c, h, lo = (Decimal(f"{x:.4f}") for x in (close, top, bottom))
        at = date(2010, 1, 1) + timedelta(n // per)
        made.append(Bar(at, c, h, lo, c, int(1000 * crowd.uniform(0.5, 2.5))))
    return tuple(made)


def _twin(name: str, counts: dict[date, tuple[int, int]]) -> Rule:
    """The row's Python twin; Zweig's reads the day's breadth, imported only while it stands."""
    if BOOK[name]["entry"] != "breadth_thrust":
        return RULES[name]()
    from desk.eponymous_zweig_breadth_thrust import Breadth  # noqa: PLC0415

    return RULES[name]({day: Breadth(*pair) for day, pair in counts.items()})  # type: ignore[call-arg]


# Each row's decisions on the five fixture series, hashed: the proof of identical trades that
# outlives its Python twin (rungs-rows-as-rules). A changed hash is a changed rule (B5, DECISIONS).
PINNED: dict[str, str] = {
    "avwap_mean_revert_high": "f9269728170b6ee9",
    "avwap_mean_revert_low": "f3cb9f3285adc89a",
    "avwap_mean_revert_week": "07c66b93a3cd2056",
    "bb_squeeze_breakout": "e85e357b6f9daccf",
    "bll_moving_average": "4fab7fe6f28a97c1",
    "bll_range_break": "a12800c338d9dabb",
    "bollinger_squeeze": "17ee5331ac438f40",
    "cci_mean_revert": "add178c2b54e9a4b",
    "cci_trend": "1751a2f194f87683",
    "clenow_momentum": "445d61ba0c4fa625",
    "connors_double_7": "024d7ff4fd3d7a03",
    "connors_percent_b": "c0a6ebcfcd27e3f4",
    "connors_rsi2": "e49cc20b59ae9a43",
    "connors_three_day_high_low": "3355b32f1df9f7a3",
    "dan_zanger_breakout": "cdfb37b7a054f3e2",
    "darvas_box": "e53f80e7166e342d",
    "demark_sequential": "b15e955c6a91dd3d",
    "donchian_breakout": "0f010eb2477f664c",
    "donchian_channel_breakout": "688d2e50ba73e28d",
    "donchian_fade_chop": "2a2ae783512a0be7",
    "dual_momentum": "2553c4ba7cffd393",
    "ema_pullback_reclaim": "56d07c90f1632f4d",
    "ema_cross": "a55efe7b2b9a83b8",
    "ema_distance_revert": "29779dbaa882d034",
    "faber_tactical": "e3e740cd7dc9a946",
    "kell_breakout": "6524f0498454f29a",
    "keltner_breakout": "fbba47faa19282c8",
    "keltner_channel_trend": "740e0378cdb11415",
    "macd_zero_cross": "adf48df437d2ee9e",
    "mansfield_rs_momentum": "91df48c7a44471e5",
    "minervini_breakout": "89b5f189c037b8a0",
    "price_vs_ema_vs_time": "d0e0e5be31fe2e71",
    "raschke_swing": "a90ea8d722dbccf4",
    "rsi_mean_revert": "9fa62e65a57f2f91",
    "rsi_momentum_ema": "463765bc097330a3",
    "rsi_trend_50": "ef1c8ac7e9b5c824",
    "super_trend": "86bdc1836ffa17bd",
    "triple_ema_stack": "fdf3cd2ab8a92a19",
    "video_donchian_20": "e8279e84ec56a761",
    "video_ema_cross_9_21": "51f0e34fe6207b5e",
    "vwap_mean_revert": "1210d88e2564e3ec",
    "weekly_reversal_jegadeesh": "a99c155880d7c216",
    "weinstein_stage": "3377a7d485b98347",
    "williams_r": "1cbc06de44c8d404",
    "zweig_breadth_thrust": "bab612f0aa487836",
}


ZWEIG = "zweig_breadth_thrust"  # the last row proven (#1382): its own check closes B4's parity
#: Rows sold by their holding (the next open, or the next day's close), never by the desk
#: engine's exit: judged on nights and days
NIGHTS = {
    n for n, row in BOOK.items() if row.get("holding", "next_open") != Holding.NEXT_OPEN.value
}


@pytest.mark.parametrize("name", sorted((BOOK.keys() | RULES) - {ZWEIG} - NIGHTS))
def test_each_spec_decides_as_its_python_rule_and_its_pin_on_every_day(name: str) -> None:
    """Every other row trades as its Python twin and its pin on the five fixture series."""
    _decides_as_its_twin_and_pin(name)


def test_zweig_breadth_thrust_row_trades_as_its_python_twin() -> None:
    """Zweig's row, read on breadth-ratio bars, trades as his Python rule and its pin."""
    _decides_as_its_twin_and_pin(ZWEIG)


def _decides_as_its_twin_and_pin(name: str) -> None:
    """The row's decisions equal its twin's (while it stands) and hash to its pin."""
    assert name in BOOK, f"{name}: a desk rule with no catalogue row"
    spec, seen, print_ = Spec.parse({"name": name, **BOOK[name]}), set(), hashlib.sha256()
    for seed in range(5):
        bars = _bars(seed, per=78 if BOOK[name].get("span") == "5m" else 1)
        draw = random.Random(seed)  # noqa: S311 - a test draw
        counts = {b.day: (draw.randint(1, 99), draw.randint(1, 99)) for b in bars}
        breadth = BOOK[name]["entry"] == "breadth_thrust"  # the row reads the breadth ratio
        mine = tuple(_run(name, SpecRule(spec), "X", ratio_bars(counts) if breadth else bars))
        if name in RULES:
            theirs = tuple(_run(name, _twin(name, counts), "X", _bars(seed)))
            assert mine == theirs, f"{name} seed {seed}: the spec differs from the rule"
        seen |= {d.action.name for d in mine}
        print_.update(repr(mine).encode())
    assert seen >= {"BUY", "SELL"}, f"{name}: the five fixture series never buy and sell"
    assert PINNED.get(name) == print_.hexdigest()[:16], f"{name}: {print_.hexdigest()[:16]}"


def test_the_overnight_baseline_buys_every_close_and_holds_one_night() -> None:
    """Row 101 of set-catalogue.md, the control: bought at every close, each a trade of its own
    sold at the next open, on every fixture series (the last close still held); no exit block of
    its own sells it, so none is left beside it (R-RUNNER-600), and it is never a published rule."""
    spec = rulebook.specs()["overnight_baseline"]
    day = rulebook.specs()["same_day_baseline"]  #: its twin for set GAP, sold at the day's close
    assert spec.holding is Holding.OVERNIGHT and day.holding is Holding.SAME_DAY
    assert {spec.name, day.name} == NIGHTS - {
        "night_gold"
    } and day.name not in ladder_epon.eponymous()
    assert "row 101 of set-catalogue.md" in spec.source and spec.params["exit"] == {}
    assert "overnight_baseline" not in ladder_epon.eponymous()
    assert "after_one_night" not in BLOCKS
    for seed in range(5):
        bars = _bars(seed, 300)
        days = [bar.day for bar in bars]
        for row in (spec, day):  #: each close wanted is a trade of its own, one a night or a day
            at = cell.Cell(
                row.name, next(x for x in LINES if x.symbol == "VUSA"), days[0], days[-1]
            )
            held = cell.run(at, bars)
            assert held.trades == tuple(map(cell.Trade, days, [*days[1:], None])), seed


def test_quarry_rows_carry_hand_derived_cases() -> None:
    """B6: the old desk's families enter as rows whose source is marked QUARRY, each proven on its
    own hand-worked cases (`Spec.parse`), none a published rule's twin, and none listed in EPON."""
    quarry = {n for n, row in BOOK.items() if row["source"].startswith(ladder_epon.QUARRY)}
    assert quarry >= {"bll_range_break", "bll_moving_average"}  #: a mistyped mark is not one
    assert quarry == {n for n, row in BOOK.items() if "quarry" in row["source"].lower()}
    assert all(Spec.parse({"name": n, **BOOK[n]}).cases for n in quarry)
    assert not quarry & set(RULES) and not quarry & set(ladder_epon.eponymous())


HIS_TREND = (
    "ema_cross",
    "triple_ema_stack",
    "ema_pullback_reclaim",
    "rsi_trend_50",
    "rsi_momentum_ema",
    "price_vs_ema_vs_time",
)


HIS_BREAKOUT = ("donchian_breakout", "keltner_breakout", "bb_squeeze_breakout", "super_trend")
#: His band widths, in deviations (the squeeze) and average true ranges (Keltner)
HIS_WIDTHS = (Decimal("1.5"), Decimal(2), Decimal("2.5"))


def test_his_six_trend_rows_trade_their_cases() -> None:
    """His six trend rows (the operator's backtest spec, 29 Nov) trade their cases."""
    assert len(HIS_TREND) == 6
    _his_rows_trade(HIS_TREND)


def test_his_four_breakout_rows_trade_their_cases() -> None:
    """His four breakout rows trade their cases, beside the published rules, never one of them;
    the squeeze's band and Keltner's ranges over his widths, in deviations and true ranges."""
    assert len(HIS_BREAKOUT) == 4
    _his_rows_trade(HIS_BREAKOUT)
    assert not set(HIS_BREAKOUT) & (set(RULES) | set(ladder_epon.eponymous()))
    squeeze = Spec.parse({"name": "bb_squeeze_breakout", **BOOK["bb_squeeze_breakout"]}).ranges
    keltner = Spec.parse({"name": "keltner_breakout", **BOOK["keltner_breakout"]}).ranges
    assert squeeze[("entry", "k")] == keltner[("entry", "mult")] == HIS_WIDTHS


HIS_MACD_CCI = ("macd_zero_cross", "cci_trend", "cci_mean_revert", "ema_distance_revert")


def test_his_macd_and_cci_rows_trade_their_cases() -> None:
    """His MACD, CCI and distance rows trade their cases, never a published rule: the CCI buys
    under minus 100 to 150 and sells over 50 to 100, or buys crossing over 50 to 100; the close
    buys 0.5 to 1.5 per cent under its average, his distances at their ends."""
    _his_rows_trade(HIS_MACD_CCI)
    assert not set(HIS_MACD_CCI) & (set(RULES) | set(ladder_epon.eponymous()))
    trend, cci, off = (Spec.parse({"name": n, **BOOK[n]}).ranges for n in HIS_MACD_CCI[1:])
    assert cci[("entry", "level")] == (100, 125, 150) and cci[("exit", "level")] == (50, 75, 100)
    assert trend[("entry", "level")] == (50, 75, 100)
    assert off[("entry", "pct")] == (Decimal("0.5"), Decimal(1), Decimal("1.5"))


#: His mean-revert rows the variants test's book (BOOK_HELD) holds room for; six wait on more
HIS_REVERT = ("rsi_mean_revert",)


def test_his_mean_revert_rows_trade_their_cases() -> None:
    """His mean-revert rows trade their cases, never a published rule; RSI_MEAN_REVERT buys at
    or under 20 to 35 and sells over 65 to 80, his levels at its ends, out on a close under
    the trend average its buy was over."""
    _his_rows_trade(HIS_REVERT)
    assert not set(HIS_REVERT) & (set(RULES) | set(ladder_epon.eponymous()))
    rsi = Spec.parse({"name": "rsi_mean_revert", **BOOK["rsi_mean_revert"]})
    levels = rsi.ranges[("entry", "pct")], rsi.ranges[("exit", "pct")]
    assert levels == ((20, 27, 35), (65, 72, 80)) and rsi.params["stop"] == rsi.params["filter"]


#: His AVWAP_MEAN_REVERT on daily bars, one row an anchor (the session's rows are intraday only)
HIS_VWAP = tuple(f"avwap_mean_revert_{anchor}" for anchor in ("week", "low", "high"))


def test_his_vwap_rows_trade_their_cases() -> None:
    """His anchored VWAP rows trade their cases, never a published rule: a close more than 0.2,
    1 or 2 per cent under the VWAP since the week's first bar or the last 5, 20 or 40-bar swing
    low or high buys; a close back at or over that VWAP sells."""
    _his_rows_trade(HIS_VWAP)
    assert not set(HIS_VWAP) & (set(RULES) | set(ladder_epon.eponymous()))
    for name in HIS_VWAP:
        ranges = Spec.parse({"name": name, **BOOK[name]}).ranges
        assert ranges[("entry", "pct")] == (Decimal("0.2"), Decimal(1), Decimal(2)), name
        assert ranges.get(("entry+exit", "n"), (5, 20, 40)) == (5, 20, 40), name


def _his_rows_trade(names: tuple[str, ...]) -> None:
    """Each row parses at his ranges, each trading its hand-derived case (`Spec.parse` holds
    it): bought, then sold."""
    for name in names:
        spec = Spec.parse({"name": name, **BOOK[name]})
        assert f"29 Nov, {name.upper()}:" in spec.source and spec.ranges and spec.cases, name
        assert all(True in case.wants and not case.wants[-1] for case in spec.cases), name


def test_his_session_vwap_rows_trade_intraday_and_a_daily_span_is_refused() -> None:
    """His VWAP_MEAN_REVERT, and AVWAP_MEAN_REVERT anchored to the session (one rule, one row,
    never two trials of it), trade on five-minute bars, a case one session's: a close past his
    distance under the session's VWAP buys, one back at or over it sells. No daily job is handed
    it, and named daily (or naming no span) it is refused: each bar would be its own session."""
    spec = rulebook.specs()["vwap_mean_revert"]
    assert spec.span is Timeframe.FIVE_MINUTES and (spec.entry, spec.exit) == SESSION_VWAP
    assert "VWAP_MEAN_REVERT, and AVWAP_MEAN_REVERT anchored to the session" in spec.source
    assert all(True in case.wants and not case.wants[-1] for case in spec.cases)
    assert "vwap_mean_revert" in rulebook.rules() and "vwap_mean_revert" not in rulebook.daily()
    row = {k: v for k, v in BOOK["vwap_mean_revert"].items() if k != "span"}
    for span in ({"span": "1d"}, {}):
        with pytest.raises(ValueError, match=r"\['back_over_vwap', 'under_vwap'\].*intraday"):
            Spec.parse({"name": "vwap_mean_revert", **row, **span})


SESSION_VWAP = ("under_vwap", "back_over_vwap")


VIDEO_ROWS = ("video_donchian_20", "video_ema_cross_9_21")


def test_the_videos_donchian_and_ema_rows_buy_stop_and_sell_and_epon_does_not_move() -> None:
    """His video's Donchian 20 and 9/21 cross: one frame (a buy only over the 200 average, a
    1.5 ATR(14) stop that never steps), its three cases a buy and sell, a sale by the stop alone
    (the same case held with no stop stays in) and a buy refused under the average (the same
    case with no filter buys); both QUARRY rows, so EPON's twenty rules are as they were."""
    specs = [Spec.parse({"name": n, **BOOK[n]}) for n in VIDEO_ROWS]
    for spec in specs:
        assert spec.source.startswith(ladder_epon.QUARRY) and not spec.ranges, spec.name
        assert (spec.stop, spec.filter) == ("atr_ratchet", "close_over_ema"), spec.name
        assert spec.params["stop"] == {"n": 14, "k": Decimal("1.5"), "step": 0}, spec.name
        assert spec.params["filter"] == {"n": 200}, spec.name
        sold, stopped, refused = (case.wants for case in spec.cases)
        assert True in sold and not sold[-1] and not any(refused), spec.name
        assert True in stopped and not stopped[-1], spec.name
        for place, case in (("stop", stopped), ("filter", refused)):  #: each its case's only cause
            row = {**BOOK[spec.name], place: f"no_{place}"}
            row["params"] = {k: v for k, v in row["params"].items() if k != place}
            mine = next(
                c for c in BOOK[spec.name]["cases"] if [bool(w) for w in c["wants"]] == list(case)
            )
            with pytest.raises(ValueError, match="gives"):
                Spec.parse({"name": spec.name, **row, "cases": [mine]})
    assert not set(VIDEO_ROWS) & (set(RULES) | set(ladder_epon.eponymous()))


def test_night_gold_buys_only_a_gold_line_at_the_close_and_sells_it_at_the_next_open(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Night gold is the baseline's night on a line whose reference data names gold, never one
    picked by its ticker: a share line is never bought, a gold line is bought at each close and
    sold at the next open, and one with no quoted spread is refused by name."""
    from desk import orders  # noqa: PLC0415
    from desk.orders import Settings  # noqa: PLC0415
    from lab import rung  # noqa: PLC0415

    spec = rulebook.specs()["night_gold"]
    base = rulebook.specs()["overnight_baseline"]
    assert spec.holding is base.holding and spec.params == base.params and spec.underlying == "GOLD"
    gold, shares = (next(x for x in LINES if x.symbol == s) for s in ("3LGO", "VUSA"))
    bars = _bars(1, 40)
    days = [bar.day for bar in bars]
    kept = cell.run(cell.Cell("night_gold", shares, days[0], days[-1]), bars)
    assert rung.priced(kept, bars, Settings(Decimal(10_000)), {}) == ()
    record = cell.run(cell.Cell("night_gold", gold, days[0], days[-1]), bars)
    assert record.trades == tuple(map(cell.Trade, days, [*days[1:], None]))
    with pytest.raises(ValueError, match="3LGO: no quoted spread"):
        rung.priced(record, bars, Settings(Decimal(10_000)), {})
    monkeypatch.setitem(orders.QUOTED, "3LGO", Decimal("0.0006"))
    done = rung.priced(record, bars, Settings(Decimal(10_000)), {})
    assert [p.held for p in done] == list(zip(days[:-1], days[1:], strict=True))
