"""The slippage command: fixture fills with a known slip give that slip, and the model's charge."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from desk import bars, book, keeper, order_times, orders, orders_parts
from desk.broker import Fill
from desk.lines import LINES, WATCHED
from desk.spans import Five
from desk.store import Bar
from desk.strategy import STRATEGIES
from lab import slippage

DECISIONS = Path(__file__).resolve().parents[2] / "docs" / "DECISIONS.md"
LINE = LINES[0]
DAY = date(2026, 11, 10)
CLOSE = Decimal(100)
AT = datetime(2026, 11, 10, 14, 30, tzinfo=UTC)
MOMENTS = {"o-x-1": AT, "o-x-1-stop": AT, "o-x-2": AT + timedelta(days=1)}


def _fill(n: str, shares: int, price: str, order: str = "o-x-1") -> Fill:
    return Fill(n, order, LINE.symbol, shares, Decimal(price), DAY)


def _prices(_line: object, moment: datetime) -> Decimal | None:
    return CLOSE if moment.date() == DAY else None


def _entry(key: str) -> str:
    """The one DECISIONS entry whose heading names key."""
    (text,) = [e for e in DECISIONS.read_text("utf-8").split("\n## ") if key in e.splitlines()[0]]
    return text


def _gap(text: str) -> Decimal:
    """The gap of the ledger's 'all lines' line an entry quotes, its measure less its model."""
    got = re.search(r"all lines: measured (-?[\d.]+)% model ([\d.]+)% gap ([+-][\d.]+)%", text)
    assert got, "DECISIONS quotes no 'all lines' line of the ledger's report"
    measured, modelled, gap = (Decimal(n) for n in got.groups())
    assert measured - modelled == gap
    return gap


def _said(judged: Mapping[str, slippage.Verdict], least: int) -> dict[str, str]:
    """One sentence per strategy, from `judge`'s verdicts."""
    return {name: slippage.say(name, got, least) for name, got in judged.items()}


def test_known_slips_are_measured_beside_the_models_charge() -> None:
    fills = [
        _fill("a", 10, "100.20"),  # bought 0.2% over the close
        _fill("b", -10, "99.90", "o-x-1-stop"),  # stop sold 0.1% under
        _fill("c", 5, "100", "o-x-2"),  # no bar yet
    ]
    rows, waiting, untimed = slippage.measure(fills, MOMENTS, _prices)
    assert waiting == 1 and untimed == ()
    (row,) = rows
    assert row.fills == 2 and row.measured == Decimal("0.0015")
    model = [
        slippage.charge(LINE, fills[0]),
        slippage.charge(LINE, fills[1]),
    ]
    assert row.model == sum(model) / 2
    buy = orders.charges(LINE, orders.Leg.BUY, 10, Decimal("100.20"), Decimal(1))
    assert model[0] * 10 * Decimal("100.20") == buy.spread + buy.slippage
    assert model[1] > model[0] * 3 / 2  # a stop slips further than a buy
    assert row.gap == row.measured - row.model
    assert "1 waiting" in slippage.report(rows, waiting, untimed)


def test_each_strategy_has_its_own_slip_and_too_few_fills_say_so() -> None:
    fills = [
        _fill("a", 10, "100.20", "o-a-1"),
        _fill("b", 10, "100.40", "o-a-2"),
        _fill("c", -10, "99.90", "o-a-3"),
        _fill("d", 10, "100.10", "o-b-1"),
    ]
    moments = {f.order_id: AT for f in fills}
    sent_by = {"o-a-1": "rsi2", "o-a-2": "rsi2", "o-a-3": "rsi2", "o-b-1": "donchian"}
    said = _said(slippage.judge(fills, moments, _prices, sent_by, 3), 3)
    assert set(said) == {"rsi2", "donchian"}
    assert "3 fills" in said["rsi2"] and "measured 0.2333%" in said["rsi2"]
    assert "gap" in said["rsi2"]
    assert "too few fills" in said["donchian"] and "gap" not in said["donchian"]
    with pytest.raises(ValueError, match="no strategy"):
        slippage.judge(fills, moments, _prices, {}, 3)


def test_a_fill_of_a_line_the_zoo_alone_trades_is_measured_never_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """money-slippage-traded-lines: a fill of a line the master trades beyond the desk's own is
    measured after them, in TRADED's order, the others' rows as before; no traded line, refused."""
    zoo = next(line for line in WATCHED if line not in LINES)
    monkeypatch.setattr(slippage, "TRADED", (*LINES, zoo))
    mine = _fill("a", 10, "100.20")
    theirs = Fill("z", "o-x-1", zoo.symbol, 10, Decimal("100.20"), DAY)
    (own,) = slippage.measure([mine], MOMENTS, _prices)[0]
    rows = slippage.measure([theirs, mine], MOMENTS, _prices)[0]
    model = slippage.charge(zoo, theirs)
    assert rows == (own, slippage.Slip(zoo, 1, own.measured, model, (own.measured - model,)))
    odd = Fill("z", "o-x-1", "NOSUCH", 1, CLOSE, DAY)
    with pytest.raises(ValueError, match="NOSUCH"):
        slippage.measure([odd], MOMENTS, _prices)


def test_each_fill_is_measured_at_its_own_moment(tmp_path: Path) -> None:
    """money-slippage-at-the-fill: each fill is set against the open of the store's five-minute
    bar holding its order's first fill moment, never its day's close (105 here); an order with
    no kept moment is named and left out; DECISIONS quotes the ledger's figure so measured."""
    opens = (CLOSE, Decimal(101))
    held = [Five(AT + timedelta(minutes=5 * n), p, p, p, p, 1) for n, p in enumerate(opens)]
    with bars.writing(tmp_path / keeper.HOT) as round_:
        round_.daily(LINE, [Bar(DAY, CLOSE, CLOSE, CLOSE, Decimal(105), 1)])
        round_.five(LINE, held)
    fills = [_fill("a", 10, "100.20", "o-a"), _fill("b", -10, "100.899", "o-b-stop")]
    fills += [_fill("c", 5, "1", "o-c"), _fill("d", 5, "1", "o-d")]
    moments = {"o-a": AT + timedelta(seconds=4.5), "o-b-stop": AT + timedelta(seconds=599)}
    moments["o-d"] = AT + timedelta(minutes=10)  # its bar not yet held
    rows, waiting, untimed = slippage.measure(fills, moments, slippage.stored(tmp_path))
    (row,) = rows
    assert (row.measured, waiting, untimed) == (Decimal("0.0015"), 1, ("o-c",))
    said = slippage.report(rows, waiting, untimed)
    assert "no kept fill moment, left out: o-c" in said.splitlines()
    assert "gap spread" in (text := _entry("(MONEY lane, money-slippage-at-the-fill)"))
    _gap(text)


def test_the_ledgers_measured_slippage_is_set_beside_the_cost_model() -> None:
    """Easing 8: the report's last word sets every fill's slip beside the model's charge, and
    DECISIONS quotes that line from the paper ledger, with the model's assumed rates as the
    code holds them; a measured slip over the model names the MONEY box that follows it up."""
    fills = [_fill("a", 10, "100.20"), _fill("b", 10, "100")]
    said = slippage.report(*slippage.measure(fills, MOMENTS, _prices)).splitlines()[-1]
    model = slippage.charge(LINE, fills[0]) / 2 + slippage.charge(LINE, fills[1]) / 2
    gap = (Decimal("0.001") - model) * 100
    assert said == f"all lines: measured 0.1000% model {model * 100:.4f}% gap {gap:+.4f}%"
    rows = slippage.measure(fills, MOMENTS, _prices)[0]
    (own,) = slippage.measure([fills[0]], MOMENTS, _prices)[0]
    assert slippage.spread(rows) is not None and slippage.spread((own,)) is None
    gaps = [Decimal("0.002") - slippage.charge(LINE, fills[0]), -slippage.charge(LINE, fills[1])]
    assert rows[0].gaps == tuple(gaps)
    sd = abs(gaps[0] - gaps[1]) / Decimal(2).sqrt()
    assert slippage.spread(rows) == (sd, sd / Decimal(2).sqrt())
    assert f"gap spread {sd * 100:.4f}% standard error" in slippage.report(rows, 0)
    assert slippage.report((), 2).splitlines()[-1] == "all lines: no fill measured, 2 waiting"
    gap = _gap(text := _entry("money-costs-calibrated"))
    assert "HALF_SPREAD 0.05%" in text and "SLIPPAGE 0.05%" in text, "the rates of that day"
    now = _entry("money-cost-not-below-measured")
    assert f"HALF_SPREAD {orders_parts.HALF_SPREAD * 100:.2f}%" in now
    assert f"SLIPPAGE {orders_parts.SLIPPAGE * 100:.2f}%" in now
    if gap > 0:
        assert set(re.findall(r"money-[a-z-]+", text)) - {"money-costs-calibrated"}


def test_the_command_prints_each_strategys_verdict_beside_the_all_lines_report(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    fills = [_fill(str(n), 10, "100.10", f"o-rsi2-{n}") for n in range(5)]
    fills.append(_fill("x", 10, "100.30", "o-donchian-1"))
    monkeypatch.setattr(book, "fills", lambda _root: fills)
    monkeypatch.setattr(order_times, "first_fills", lambda _root: {f.order_id: AT for f in fills})
    monkeypatch.setattr(slippage, "stored", lambda _home: _prices)
    assert slippage.main({"KESTREL2_DATA": str(tmp_path)}) == 0
    out = capsys.readouterr().out
    assert "all lines" in out
    (lone,) = [s for s in out.splitlines() if s.startswith("donchian:")]
    assert "unjudged, too few fills" in lone
    assert [s for s in out.splitlines() if s.startswith("rsi2:")]


def test_each_strategys_slip_is_judged_against_the_a_gates_limit_of_one_and_a_quarter_times_the_model(  # noqa: E501 - the check is named by the card
) -> None:
    """A strategy costing at most 1.25 times the model is within, one over is told over."""
    day, at, close = date(2026, 11, 10), datetime(2026, 11, 10, 14, 30, tzinfo=UTC), Decimal(100)
    line = LINES[0]
    fills = [
        Fill("a", "o-a-1", line.symbol, 10, close, day),
        Fill("b", "o-a-2", line.symbol, 10, close, day),
        Fill("c", "o-b-1", line.symbol, 10, Decimal("101"), day),
        Fill("d", "o-b-2", line.symbol, 10, Decimal("101"), day),
        Fill("e", "o-c-1", line.symbol, 10, close, day),
    ]
    sent = {"o-a-1": "calm", "o-a-2": "calm", "o-b-1": "dear", "o-b-2": "dear", "o-c-1": "rare"}
    said = _said(
        slippage.judge(fills, {f.order_id: at for f in fills}, lambda _l, _m: close, sent, 2), 2
    )
    assert "within the A-GATE's 1.25 times the model" in said["calm"]
    assert "over the A-GATE's 1.25 times the model" in said["dear"]
    assert "unjudged" in said["rare"] and "within" not in said["rare"]


def test_the_command_keeps_each_strategys_verdict_where_the_a_gate_reads_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """RB-794: the night's verdict of each strategy is kept, one entry each, not only printed."""
    fills = [Fill(str(n), f"o-rsi2-{n}", LINE.symbol, 10, CLOSE, DAY) for n in range(5)]
    fills.append(Fill("x", "o-donchian-1", LINE.symbol, 10, CLOSE, DAY))
    monkeypatch.setattr(book, "fills", lambda _root: fills)
    monkeypatch.setattr(order_times, "first_fills", lambda _root: {f.order_id: AT for f in fills})
    monkeypatch.setattr(slippage, "stored", lambda _home: lambda _l, _m: CLOSE)
    assert slippage.main({"KESTREL2_DATA": str(tmp_path)}) == 0
    kept = tmp_path / "desk" / "fill_costs.jsonl"
    rows = [json.loads(s) for s in kept.read_text("utf-8").splitlines() if s.strip()]
    by = {r["strategy"]: r for r in rows}
    assert {"rsi2", "donchian"} <= set(by)
    assert by["rsi2"]["verdict"] == "within" and by["rsi2"]["fills"] == 5
    assert by["donchian"]["verdict"] == "unjudged" and by["donchian"]["fills"] == 1


def test_the_kept_fill_costs_carry_the_whole_pot_judged_against_the_a_gates_limit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """RB-794: the A-GATE judges the pot as a whole, so the night keeps the pot's cost too."""
    line, day, close = LINES[0], date(2026, 11, 10), Decimal(100)
    at = datetime(2026, 11, 10, 14, 30, tzinfo=UTC)
    fills = [
        Fill(f"a{n}", f"o-rsi2-{n}", line.symbol, 10, Decimal("100.10"), day) for n in range(5)
    ]
    fills += [
        Fill(f"b{n}", f"o-donchian-{n}", line.symbol, 10, Decimal("100.30"), day) for n in range(5)
    ]

    def night(planted: list[Fill], home: Path) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
        monkeypatch.setattr(book, "fills", lambda _root: planted)
        moments = {f.order_id: at for f in planted}
        monkeypatch.setattr(order_times, "first_fills", lambda _root: moments)
        monkeypatch.setattr(slippage, "stored", lambda _home: lambda _l, _m: close)
        assert slippage.main({"KESTREL2_DATA": str(home)}) == 0
        kept = home / "desk" / "fill_costs.jsonl"
        rows = [json.loads(s) for s in kept.read_text("utf-8").splitlines() if s.strip()]
        pot = home / "desk" / "fill_costs_pot.json"
        assert pot.exists(), "no record of the whole pot's fill costs is kept"
        return {r["strategy"]: r for r in rows}, json.loads(pot.read_text("utf-8"))

    by, pot = night(fills, tmp_path / "ten")
    assert {"rsi2", "donchian"} <= set(by) and by["rsi2"]["fills"] == 5
    assert pot["fills"] == 10
    each = [
        (Decimal(by[s]["measured_pct"]), Decimal(by[s]["model_pct"])) for s in ("rsi2", "donchian")
    ]
    measured = Decimal(sum(m for m, _ in each) / 2)
    model = Decimal(sum(m for _, m in each) / 2)
    assert Decimal(pot["measured_pct"]) == measured
    assert Decimal(pot["model_pct"]) == model
    want = "within" if measured <= slippage.G2_COST_LIMIT * model else "over"
    assert pot["verdict"] == want
    assert pot["limit_times_model"] == str(slippage.G2_COST_LIMIT)
    _, few = night(fills[:3], tmp_path / "three")
    assert few["fills"] == 3 and few["verdict"] == "unjudged"
    assert few["measured_pct"] is None


def test_every_one_of_the_five_is_kept_each_night_and_one_with_no_fill_reads_not_known(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """RB-794: the night's fill costs name each of the five; a dear one is told over alone."""
    probe = Fill("m", f"20261110-rsi2_pullback-{LINE.symbol}", LINE.symbol, 10, CLOSE, DAY)
    dear = CLOSE * (1 + 3 * slippage.charge(LINE, probe))
    fills = [
        Fill(f"r{n}", f"20261110-rsi2_pullback-{LINE.symbol}-{n}", LINE.symbol, 10, dear, DAY)
        for n in range(5)
    ]
    fills += [
        Fill(f"b{n}", f"20261110-bollinger_pullback-{LINE.symbol}-{n}", LINE.symbol, 10, CLOSE, DAY)
        for n in range(5)
    ]
    monkeypatch.setattr(book, "fills", lambda _root: fills)
    monkeypatch.setattr(order_times, "first_fills", lambda _root: {f.order_id: AT for f in fills})
    monkeypatch.setattr(slippage, "stored", lambda _home: lambda _l, _m: CLOSE)
    assert slippage.main({"KESTREL2_DATA": str(tmp_path)}) == 0
    kept = (tmp_path / "desk" / "fill_costs.jsonl").read_text("utf-8").splitlines()
    by = {r["strategy"]: r for r in (json.loads(s) for s in kept if s.strip())}
    assert set(STRATEGIES) <= set(by), f"no kept record for {sorted(set(STRATEGIES) - set(by))}"
    assert by["rsi2_pullback"]["verdict"] == "over"
    assert by["bollinger_pullback"]["verdict"] == "within"
    for name in set(STRATEGIES) - {"rsi2_pullback", "bollinger_pullback"}:
        assert by[name]["fills"] == 0 and by[name]["verdict"] == "not known", by[name]
        assert by[name]["measured_pct"] is None


def test_each_kept_fill_cost_names_the_last_trading_day_its_fills_reach(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Each kept record and the pot name the last day their fills reach; none filled, None."""
    later = DAY + timedelta(days=1)
    rsi, brk = (f"20261110-{n}-{LINE.symbol}" for n in ("rsi2_pullback", "breakout_20_10"))
    fills = [Fill(f"r{n}", f"{rsi}-{n}", LINE.symbol, 10, CLOSE, DAY) for n in range(5)]
    fills.append(Fill("b", f"{brk}-1", LINE.symbol, 10, CLOSE, later))
    monkeypatch.setattr(book, "fills", lambda _root: fills)
    monkeypatch.setattr(order_times, "first_fills", lambda _root: {f.order_id: AT for f in fills})
    monkeypatch.setattr(slippage, "stored", lambda _home: lambda _l, _m: CLOSE)
    assert slippage.main({"KESTREL2_DATA": str(tmp_path)}) == 0
    kept = (tmp_path / "desk" / "fill_costs.jsonl").read_text("utf-8").splitlines()
    by = {r["strategy"]: r for r in (json.loads(s) for s in kept if s.strip())}
    assert by["rsi2_pullback"]["through"] == DAY.isoformat(), by["rsi2_pullback"]
    assert by["breakout_20_10"]["through"] == later.isoformat(), by["breakout_20_10"]
    pot = json.loads((tmp_path / "desk" / "fill_costs_pot.json").read_text("utf-8"))
    assert pot["through"] == later.isoformat(), pot
    for name in set(STRATEGIES) - {"rsi2_pullback", "breakout_20_10"}:
        assert "through" in by[name] and by[name]["through"] is None, by[name]
