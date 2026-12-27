"""Each find goes once to the ladder's waiting list, whole (RB-828)."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk.store import Bar
from lab import grid_queue, universe
from lab.grid_finds import Found, Kind

FAMILY = "price_vs_ema_vs_time"
WHERE = {"family": "ema_cross", "line": "SPY", "timeframe": "daily", "stop": "trail"}


def test_a_find_is_written_once_with_all_its_parts_and_a_lead_or_refusal_is_refused(
    tmp_path: Path,
) -> None:
    """Two finds, one put twice, read back as two whole entries; a lead and a refusal refused."""
    path = tmp_path / "waiting.jsonl"
    assert grid_queue.waiting(path) == ()
    first = Found(Kind.FIND, (5, 25), "(5, 25) 2 deep and earns on later years")
    second = Found(Kind.FIND, (20, Decimal("0.5")), "(20, 0.5) 2 deep and earns on later years")
    grid_queue.add(path, first, tries=77224, **WHERE)
    other = {"family": "kell_breakout", "line": "VUSA", "timeframe": "1h", "stop": "atr"}
    grid_queue.add(path, second, tries=27, **other)
    grid_queue.add(path, first, tries=77224, **WHERE)
    kept = path.read_bytes()
    for bad in (Found(Kind.LEAD, (5, 25), "a lead"), Found(Kind.REFUSED, None, "no plateau")):
        with pytest.raises(ValueError, match=bad.kind.value):
            grid_queue.add(path, bad, tries=9, **WHERE)
    assert path.read_bytes() == kept
    assert grid_queue.waiting(path) == (
        grid_queue.Entry("ema_cross", (5, 25), "SPY", "daily", "trail", 77224),
        grid_queue.Entry("kell_breakout", (20, Decimal("0.5")), "VUSA", "1h", "atr", 27),
    )


def test_each_find_joins_the_ladders_list_once_with_its_rule_line_bars_stop_and_tries(
    tmp_path: Path,
) -> None:
    """A find with no tries is refused and leaves no file; one with tries is kept whole."""
    path = tmp_path / "waiting.jsonl"
    find = Found(Kind.FIND, (30, 30), "(30, 30) 2 deep and earns on later years")
    with pytest.raises(ValueError, match="tries"):
        grid_queue.add(path, find, tries=0, **WHERE)
    assert not path.exists()
    grid_queue.add(path, find, tries=1, **WHERE)
    assert grid_queue.waiting(path) == (
        grid_queue.Entry("ema_cross", (30, 30), "SPY", "daily", "trail", 1),
    )


def _days(n: int) -> list[date]:
    """n weekdays ending on the last Friday of October 2025, before the seal."""
    out: list[date] = []
    day = date(2025, 10, 31)
    while len(out) < n:
        if day.weekday() < 5:
            out.append(day)
        day -= timedelta(days=1)
    return out[::-1]


def _trades(earn_before: bool, earn_after: bool) -> list[tuple[int, int, str, str]]:
    """40 trades sold before bar 1,000 and 40 bought after it, 2 and 4 per cent by turns."""
    made = []
    for half, earn in ((range(5, 805, 20), earn_before), (range(1005, 1485, 12), earn_after)):
        for k, bought in enumerate(half):
            up = ("102", "104")[k % 2]
            made.append((bought, bought + 6, "100", up if earn else str(200 - int(up))))
    return made


def _plant(folder: Path, bars: Sequence[Bar], later_30_earns: bool) -> None:
    """The grind's kept file for VUSA: a key line, then a line a setting holding its three stops."""
    folder.mkdir(exist_ok=True)
    key = f"{FAMILY} {hashlib.sha256(repr(tuple(bars)).encode()).hexdigest()}"
    lines = [json.dumps(key)]
    for value in (10, 20, 30, 40, 50):
        rows = []
        for stop in ("fixed", "support_trail", "atr_ratchet"):
            earns = stop == "fixed" and value in (20, 30, 40)
            after = earns and (value != 30 or later_30_earns)
            trades = _trades(earns, after)
            rows.append([[value], stop, trades, 0.0, 0.0, 0.0, None, ""])
        lines.append(json.dumps(rows))
    (folder / f"{FAMILY}-LSE-VUSA.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_the_grinds_kept_rows_put_their_one_find_on_the_ladders_list_once(tmp_path: Path) -> None:
    """Three neighbours earning before and after the cut under the fixed stop: one find, (30,)."""
    flat = Decimal(100)
    bars = [Bar(d, flat, flat, flat, flat, 1000) for d in _days(1500)]
    vusa = {(each.venue, each.symbol): each for each in universe.UNIVERSE}[("LSE", "VUSA")]

    def bars_of(line: object) -> Sequence[Bar]:
        assert line == vusa
        return bars

    folder, path = tmp_path / "grind", tmp_path / grid_queue.WAITING_FILE
    _plant(folder, bars, later_30_earns=True)
    grid_queue.judge_kept(folder, bars_of, path)
    assert grid_queue.waiting(path) == (
        grid_queue.Entry(FAMILY, (30,), "LSE-VUSA", "daily", "fixed", 15),
    )
    kept = path.read_bytes()
    grid_queue.judge_kept(folder, bars_of, path)
    assert path.read_bytes() == kept

    other, none = tmp_path / "other", tmp_path / "none.jsonl"
    _plant(other, bars, later_30_earns=False)
    grid_queue.judge_kept(other, bars_of, none)
    assert grid_queue.waiting(none) == ()
