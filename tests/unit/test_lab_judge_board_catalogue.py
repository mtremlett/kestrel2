"""RB-351: the board judges each rule of the research catalogue by its name."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date, timedelta
from decimal import Decimal

import numpy as np
import pytest
from numpy.typing import NDArray

from desk.lines import LINES
from desk.store import Bar
from lab import judge_board as jb
from lab import judge_book, judge_catalogue_tries, judge_luck, judge_strategies, judge_tries
from lab.judge_holdings import Holdings

RAN = date(2026, 12, 14)
DAYS = 700


@pytest.fixture(autouse=True)
def _given(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """The board's rungs handed over proved, and no catalogue rule left registered."""
    monkeypatch.setattr(jb, "_up", lambda: jb.BOARD_RUNGS)
    yield
    judge_strategies.CATALOGUE.clear()


def _walk(seed: int) -> NDArray[np.int64]:
    """Ten kinds' closes, whole pence, each a driftless random walk."""
    rng = np.random.default_rng(seed)
    steps = rng.normal(0, 0.01, (DAYS, len(judge_strategies.BROAD)))
    return np.round(10_000 * np.exp(np.cumsum(steps, axis=0))).astype(np.int64)


def _fund(closes: list[int]) -> list[Bar]:
    return [
        Bar(
            date(2020, 1, 1) + timedelta(n),
            Decimal(c),
            Decimal(c + 1),
            Decimal(c - 1),
            Decimal(c),
            0,
        )
        for n, c in enumerate(closes)
    ]


def test_a_registered_catalogue_rule_is_held_from_the_day_after_its_decision() -> None:
    """The board's one `held` serves a catalogue rule's decisions, a day late, and refuses a shape
    that is not the closes'."""
    closes = _walk(1)
    decided = np.zeros(closes.shape, dtype=np.int64)
    decided[10:20, 2] = judge_book.FULL // 9
    judge_strategies.CATALOGUE["rule_x"] = decided
    got = judge_strategies.held("rule_x", closes)
    assert np.array_equal(got[1:], decided[:-1]) and not got[0].any()
    judge_strategies.CATALOGUE["rule_y"] = decided[:-1]
    with pytest.raises(ValueError, match="rule_y"):
        judge_strategies.held("rule_y", closes)


def test_the_board_gives_a_catalogue_rule_a_row_and_names_and_skips_one_the_funds_cannot_feed() -> (
    None
):
    """Asked by name, a rule of the book on daily bars gets a row ending in the day; one the funds'
    daily bars cannot feed is named and skipped with its reason, never a crash."""
    rng = np.random.default_rng(5)
    walk = np.round(10_000 * np.exp(np.cumsum(rng.normal(0, 0.01, (DAYS, 10)), axis=0))).astype(int)
    lines = LINES[:10]
    funds = {ln.symbol: _fund([int(x) for x in walk[:, i]]) for i, ln in enumerate(lines)}
    row = jb.rows(lambda ln: funds[ln.symbol], lines, RAN, only="donchian_channel_breakout")
    assert row[0].startswith("donchian_channel_breakout") and f"judged {RAN}" in row[0]
    skipped = jb.rows(lambda ln: funds[ln.symbol], lines, RAN, only="mansfield_rs_momentum")
    assert skipped[0].startswith("mansfield_rs_momentum: skipped, ") and len(skipped) == 1


def test_the_luck_mark_a_catalogue_rule_must_beat_counts_every_rule_tried_and_193_no_edge_rules_pass_none() -> (  # noqa: E501 - the card names this check
    None
):
    """The mark for a catalogue rule counts every rule and setting tried, never under the four's
    3.16; 193 planted rules with no edge, each judged at that mark, none passes."""
    tries = judge_catalogue_tries.tried()
    assert len(tries) >= 193
    mark = judge_tries.mark(max(1, judge_tries.count(tries)))
    assert mark >= judge_tries.FLOOR_MARK
    closes = _walk(2)
    passed = 0
    for seed in range(193):
        rng = np.random.default_rng(1000 + seed)
        decided = np.zeros(closes.shape, dtype=np.int64)
        decided[:, 0] = rng.integers(0, 2, DAYS) * judge_book.FULL  #: a coin decides each day
        judge_strategies.CATALOGUE[f"plant_{seed}"] = decided
        book, trades = Holdings(f"plant_{seed}", closes, ()).own_book()
        got = judge_luck.read(book, 0.0, trades, mark)
        passed += not isinstance(got, judge_luck.Nothing) and got.figure >= mark
    assert passed == 0
