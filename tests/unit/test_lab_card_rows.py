"""Known answers for the faithful cards written as rows: each card's own made-up test is its row's
known answer, every number of every row is pinned by it, and a wrong row is refused by name."""

import tomllib
from collections.abc import Iterator
from copy import deepcopy
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from desk import venues
from desk.store import Bar
from lab import card_rows

ROWS = {path.stem: path for path in sorted(card_rows.CARDS.glob("*.toml"))}
NOT_SETTINGS = {"cases", "card", "card_sha256"}


def _raw(name: str) -> dict[str, Any]:
    """A row as its file writes it."""
    return tomllib.loads(ROWS[name].read_text(encoding="utf-8"))


def _steps(part: Any, key: Any = "") -> Iterator[Any]:
    """A part of a row with one of its numbers, or its month or quarter's end, moved, in turn."""
    if part in ("month_end", "quarter_end"):
        yield "quarter_end" if part == "month_end" else "month_end"
    elif isinstance(part, int | float):
        step = 0.05 if key == "over" else 1
        yield from (part - step, part + step)
    elif isinstance(part, list):
        for at, one in enumerate(part):
            yield from ([*part[:at], other, *part[at + 1 :]] for other in _steps(one))
    elif isinstance(part, dict):
        for name, one in part.items():
            rest = {k: v for k, v in part.items() if k != name}
            yield from ({**rest, name: other} for other in _steps(one, name))
            if name.isdigit():
                yield from ({**rest, str(int(name) + by): one} for by in (-1, 1))


def test_the_eight_cards_less_the_one_fund_pattern_are_rows() -> None:
    """Each stands: its own made-up test passed, or it could not have been read."""
    assert set(card_rows.rows()) == set(ROWS)
    assert set(ROWS) >= {"g1402", "g1405", "g2343", "g2344", "g2549", "g2715", "g2748"}


@pytest.mark.parametrize("name", ROWS)
def test_no_number_of_a_row_can_move_without_its_test_failing(name: str) -> None:
    """A row whose cases still pass with a setting a step away would prove nothing."""
    raw = _raw(name)
    moved = [
        {**raw, key: other} for key in raw.keys() - NOT_SETTINGS for other in _steps(raw[key], key)
    ]
    assert moved
    for other in moved:
        with pytest.raises(ValueError, match=name):
            card_rows.Row.parse(name, other)
            pytest.fail(f"{name} stands with {({k: v for k, v in other.items() if k != 'cases'})}")


def test_the_same_card_on_its_other_basket_holds_what_the_card_says() -> None:
    """g1402's card: without SHY the second month holds TIP, so the row says which basket it ran."""
    raw = _raw("g1402")
    raw["lines"].remove("SHY")
    del raw["cases"][0]["closes"]["SHY"]
    with pytest.raises(ValueError, match="g1402: case 0"):
        card_rows.Row.parse("g1402", raw)
    raw["cases"][0]["wants"] = ["TLT", "TIP"]
    assert card_rows.Row.parse("g1402", raw).lines == ("JNK", "TLT", "IEF", "TIP")


@pytest.mark.parametrize("name", ROWS)
def test_no_holding_moves_when_later_days_are_added(name: str) -> None:
    """On two years and a half of daily closes, what is held after a day is the same with every
    later day cut off; the row trades, and never holds more than the account. A row that reads
    longer than two years before its first trade is given four years more."""
    row = card_rows.rows()[name]
    first = date(2020 if row.warm > 2 * 12 * card_rows.A_MONTH else 2024, 1, 2)
    days = venues.sessions("US", first, date(2026, 6, 30))
    moves = np.random.default_rng(5).normal(0.0005, 0.01, (len(days), len(row.reads)))
    closes = np.asarray(100 * np.exp(np.cumsum(moves, axis=0)), dtype=np.float64)
    bars = [_swung(days, fund, seed) for seed, fund in enumerate(closes.T)]
    whole = row.asked(bars, days)
    assert whole.any() and whole.sum(axis=1).max() <= 1 + 1e-9
    for cut in range(1, len(days), 7 if row.rule is None else 41):
        assert np.array_equal(row.asked([one[:cut] for one in bars], days[:cut]), whole[:cut])


def _swung(days: tuple[date, ...], closes: Any, seed: int) -> list[Bar]:
    """Whole bars at the closes, each opened, swung and traded as chance has it, so a daily rule
    that reads highs, lows, opens or volume is asked with days it could fire on."""
    draws = np.random.default_rng(seed).uniform(0, 0.015, (len(days), 3))
    out = []
    for day, close, (up, down, gap) in zip(days, closes, draws, strict=True):
        high, low = close * (1 + up), close * (1 - down)
        prices = (min(high, max(low, close * (1.0075 - gap))), high, low, close)
        opened, top, bottom, last = (Decimal(str(round(float(p), 4))) for p in prices)
        out.append(Bar(day, opened, top, bottom, last, int(1e6 * (1 + 100 * gap))))
    return out


def test_closes_of_other_days_or_funds_are_refused() -> None:
    """A grid that is not a day by fund read would shift every answer without a word."""
    days = venues.sessions("US", date(2024, 1, 2), date(2025, 6, 30))
    with pytest.raises(ValueError, match="g2344"):
        card_rows.rows()["g2344"].decide(np.ones((len(days), 1)), days)


def test_a_fund_not_yet_listed_holds_the_whole_row_back() -> None:
    """Nothing is held until every fund the row reads has the history its figures need."""
    row = card_rows.rows()["g2549"]
    days = venues.sessions("US", date(2024, 1, 2), date(2026, 6, 30))
    closes = np.exp(np.outer(np.arange(len(days)), np.linspace(0.0001, 0.001, len(row.reads))))
    listed = days.index(date(2025, 1, 31))
    closes[:listed, row.reads.index("SHY")] = np.nan
    held = row.decide(closes, days).any(axis=1)
    assert days[int(np.argmax(held))] == date(2026, 1, 30)


@pytest.mark.parametrize(
    ("name", "change", "why"),
    [
        ("g2344", {"mood": 1}, "mood"),
        ("g2344", {"when": "full_moon"}, "full_moon"),
        ("g2344", {"fill": "best_price"}, "best_price"),
        ("g2344", {"gate": {"most": []}}, "most"),
        ("g2344", {"gate": {"all": [{"gain": "SLV", "months": 12, "over": 0}]}}, "SLV"),
        ("g2344", {"gate": {"all": [{"score": "GLD", "over": 0}]}}, "score"),
        ("g2344", {"cases": []}, "cases"),
        ("g2344", {"lines": ["GLD", "GLD"]}, "twice"),
        ("g1402", {"score": {"mean": 3}}, "mean"),
        ("g1402", {"score": {"blend": 3, "divide": 1}}, "items"),
        ("g1402", {"pick": {"top": 6}}, "top"),
        ("g2549", {"map": {"SPY": "UPRO"}}, "UPRO"),
        ("g2343", {"map": {"SLV": "GLD"}}, "SLV"),
        ("g2343", {"lines": ["GLD", "SLV"], "pick": {"top": 1}}, "pick"),
        ("g1402", {"pick": {"top": 1, "of": ["JNK", "TLT"]}}, "never bought"),
        ("g2549", {"else": {"worst": ["SHY"]}}, "worst"),
        ("g2715", {"when": {"window": {"anchor": "easter", "from": -3, "to": 5}}}, "easter"),
        ("g2715", {"gate": {"all": [{"gain": "GLD", "months": 1, "over": 0}]}}, "window"),
    ],
)
def test_a_row_naming_a_part_the_list_lacks_is_refused_by_name(
    name: str, change: dict[str, Any], why: str
) -> None:
    """The list of parts is closed: no other word, fund or shape is guessed at."""
    with pytest.raises(ValueError, match=f"(?s){name}.*{why}"):
        card_rows.Row.parse(name, {**deepcopy(_raw(name)), **change})


def test_a_file_that_fails_its_own_test_stops_the_reading_of_the_folder(tmp_path: Path) -> None:
    """A row is never skipped: the folder is not read while one of its rows is wrong."""
    text = ROWS["g2344"].read_text(encoding="utf-8")
    (tmp_path / "g2344.toml").write_text(text.replace('wants = ["GLD"]', 'wants = [""]'), "utf-8")
    with pytest.raises(ValueError, match="g2344: case 0"):
        card_rows.rows(tmp_path)
