"""The market read of the one daily book (PLUMB 8-i), against a separate calculation."""

from __future__ import annotations

from math import floor, sqrt

import numpy as np
import pytest

from lab import judge_book, judge_market

N = 300


def _world(seed: int) -> tuple[list[float], list[float], list[list[float]], list[tuple[int, int]]]:
    """A book, its market, three lines and each line's judged days; each line's early days soar
    or crash, those days being before it was judged."""
    rng = np.random.default_rng(seed)
    market = rng.normal(0.0003, 0.01, N)
    book = 0.5 * market + rng.normal(0.0004, 0.005, N)
    spans = [(0, N - 1), (60, N - 1), (120, 250)]
    lines = []
    for first, _ in spans:
        row = 0.8 * market + rng.normal(0.0002, 0.006, N)
        row[:first] += rng.choice([-0.05, 0.05]) if first else 0.0
        lines.append(row)
    return book.tolist(), market.tolist(), [r.tolist() for r in lines], spans


def _errors(x: list[float]) -> float:
    """Widened errors of the mean from nothing, worked in plain lists and loops."""
    n = len(x)
    mean = sum(x) / n
    d = [v - mean for v in x]
    g0 = sum(v * v for v in d) / n
    lags = min(n - 1, floor(4 * (n / 100) ** (2 / 9)))
    total = 1.0 + sum(
        2 * (1 - k / (lags + 1)) * sum(d[i] * d[i - k] for i in range(k, n)) / n / g0
        for k in range(1, lags + 1)
    )
    return mean / sqrt(g0 * max(1.0, total) / n)


def _separate(world: tuple, judged_only: bool = True) -> tuple[float, float, float]:  # type: ignore[type-arg]
    """The link, and the errors after the market and after the lines, by plain loops."""
    book, market, lines, spans = world
    mb, mm = sum(book) / N, sum(market) / N
    link = sum((b - mb) * (m - mm) for b, m in zip(book, market, strict=True)) / sum(
        (m - mm) ** 2 for m in market
    )
    rest = []
    for t in range(N):
        on = [
            r[t] for r, (a, z) in zip(lines, spans, strict=True) if a <= t <= z or not judged_only
        ]
        rest.append(book[t] - sum(on) / len(on))
    return link, _errors([b - link * m for b, m in zip(book, market, strict=True)]), _errors(rest)


def _read(world: tuple, judged_only: bool = True) -> judge_market.Read:  # type: ignore[type-arg]
    """The module's read of a world."""
    book, market, lines, spans = world
    spans = spans if judged_only else [(0, N - 1)] * len(spans)
    got = judge_market.read(
        judge_book.Book((), np.array(book)),
        np.array(market),
        [judge_market.Line(np.array(r), a, z) for r, (a, z) in zip(lines, spans, strict=True)],
    )
    assert isinstance(got, judge_market.Read)
    return got


def test_a_line_counts_on_its_judged_days_alone_and_what_is_left_after_the_market_equals_the_separate_calculation(  # noqa: E501 - the check is named by the card
) -> None:  # noqa: E501 - the check is named by the card
    """In 20 worlds the three figures equal the separate ones; a rise before a line joins changes
    nothing; letting the unjudged days in, on purpose, is caught."""
    for seed in range(20):
        world = _world(seed)
        link, after_market, after_lines = _separate(world)
        got = _read(world)
        assert (got.link, got.after_market_errors, got.after_lines_errors) == pytest.approx(
            (link, after_market, after_lines), rel=1e-9
        )
        calm = _world(seed)
        for row, (first, _) in zip(calm[2], calm[3], strict=True):
            row[:first] = [0.0] * first
        assert _read(calm) == _read(world)
        assert (
            abs(_read(world, judged_only=False).after_lines_errors - got.after_lines_errors) > 1e-9
        )
        assert _separate(world, judged_only=False)[2] != pytest.approx(after_lines, rel=1e-6)


def test_a_read_that_cannot_be_made_or_a_line_off_the_books_days_is_named() -> None:
    """A market that never moves is nothing; a day no line is judged on, or a line of the wrong
    length, is a named fault."""
    book = judge_book.Book((), np.array(_world(0)[0]))
    flat = np.zeros(N)
    line = judge_market.Line(np.zeros(N), 0, N - 1)
    assert isinstance(judge_market.read(book, flat, [line]), judge_market.Nothing)
    moving = np.array(_world(0)[1])
    with pytest.raises(ValueError, match="day 0 is judged on no line"):
        judge_market.read(book, moving, [judge_market.Line(np.zeros(N), 5, N - 1)])
    with pytest.raises(ValueError, match="line 0"):
        judge_market.read(book, moving, [judge_market.Line(np.zeros(N - 1), 0, N - 2)])
