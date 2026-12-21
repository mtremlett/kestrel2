"""The market read of the one daily book (PLUMB 8-i), against a separate calculation."""

from __future__ import annotations

from math import floor, sqrt
from statistics import pstdev

import numpy as np
import pytest

from lab import judge_book, judge_market

N = 600


def _world(seed: int) -> tuple[list[float], list[float], list[list[float]], list[tuple[int, int]]]:
    """A book, its market, three lines and each line's judged days; each line's early days soar
    or crash, those days being before it was judged."""
    rng = np.random.default_rng(seed)
    market = rng.normal(0.0003, 0.01, N)
    book = 0.5 * market + rng.normal(0.0004, 0.005, N)
    spans = [(0, N - 1), (60, N - 1), (120, 500)]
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
        rest.append(sum(on) / len(on))
    return (
        link,
        _errors([b - link * m for b, m in zip(book, market, strict=True)]),
        _errors(_equal(book, rest)),
    )


def _equal(book: list[float], holding: list[float]) -> list[float]:
    """The book less the holding, the riskier of the two mixed with cash to the other's risk, by
    the 252 days before each day."""
    out = []
    for t in range(252, len(book)):
        mine, theirs = pstdev(book[t - 252 : t]), pstdev(holding[t - 252 : t])
        least = min(mine, theirs)
        out.append(book[t] * least / mine - holding[t] * least / theirs)
    return out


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


DAYS = 5040  #: twenty years


def _asked(book: np.ndarray, holding: np.ndarray) -> judge_market.Read | judge_market.Nothing:  # type: ignore[type-arg]
    """A book beside a holding that is both its market and its one line."""
    line = judge_market.Line(holding, 0, len(holding) - 1)
    return judge_market.read(judge_book.Book((), book), holding, [line])


def _rising(seed: int) -> np.ndarray:  # type: ignore[type-arg]
    """A holding's days over cash: a yearly Sharpe of about 0.8 at 16% risk."""
    return np.asarray(np.random.default_rng(seed).normal(0.0005, 0.01, DAYS))


@pytest.mark.parametrize("exposure", [0.1, 0.5, 1.0, 2.0, 3.0])
def test_the_holding_at_any_steady_exposure_comes_out_at_nothing(exposure: float) -> None:
    """Held beside cash or with borrowed money: nothing left; after any charge, below nothing."""
    for seed in range(5):
        holding = _rising(seed)
        assert isinstance(_asked(exposure * holding, holding), judge_market.Nothing)
        charged = _asked(
            exposure * holding - 0.00002 * (np.arange(DAYS) % 21 == 0), holding
        )  #: two hundredths of a hundredth a month
        assert isinstance(charged, judge_market.Read)
        assert charged.after_lines_errors < 0


def test_a_steadier_book_with_true_skill_stands_and_one_with_none_does_not() -> None:
    """At half the holding's risk a yearly Sharpe of 2 earns about what the holding does, and
    stands; with no edge, or the holding's own Sharpe, none of 20 does."""
    stood = {0.0: 0, 0.8: 0, 2.0: 0}
    for sharpe in stood:
        for seed in range(20):
            own = np.random.default_rng([seed, 1]).normal(sharpe * 0.005 / 252**0.5, 0.005, DAYS)
            got = _asked(own, _rising(seed))
            assert isinstance(got, judge_market.Read)
            stood[sharpe] += got.after_lines_errors >= 2.0
    assert stood[2.0] >= 16
    assert stood[0.0] == 0
    assert stood[0.8] <= 2


def test_the_scale_of_a_day_reads_only_the_days_before_it() -> None:
    """Later days changed, no earlier day's comparison moves; days before the book first moves and
    the year that sets its scale are not judged."""
    rng = np.random.default_rng(3)
    holding, book = _rising(3), rng.normal(0.0002, 0.005, DAYS)
    book[:300] = 0.0
    kept = judge_market.at_equal_risk(book, holding)
    assert len(kept) == DAYS - 300 - judge_market.SCALE_DAYS
    later, wild = book.copy(), holding.copy()
    later[3000:] *= 7
    wild[3000:] *= 3
    cut = 3000 - 300 - judge_market.SCALE_DAYS
    assert np.array_equal(judge_market.at_equal_risk(later, wild)[:cut], kept[:cut])
