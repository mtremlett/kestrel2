"""The fifth rung, two regime windows judged apart (R-RUNNER-122), proven alone: a planted edge
passes, noise at about the stated rate, a power curve is recorded, a broken copy is caught."""

from __future__ import annotations

import random
from collections.abc import Sequence
from datetime import date, timedelta
from decimal import Decimal

import pytest
from test_lab_rung import FREE, POUND, TEN_K, _walk, line_of

from desk.store import Bar
from lab import cell, rung, rung_regimes
from lab.cell import Cell, Key, Trade
from lab.rung import Answer, Priced
from lab.rung_regimes import Regimes

DAY = date(2020, 1, 1)
KEY = Key(Cell("breakout_20_10", line_of("VUSA"), DAY, DAY), "tape", "data")
CUT = DAY + timedelta(1000)
PER_WINDOW, SD = 40, 0.01  #: trades in each window, and the spread of one trade's return
#: P(t >= 2) of forty gains of no mean: the stated rate of one window clearing the bar by chance
CHANCE = 0.0264


def _cell(bars: Sequence[Bar]) -> Regimes:
    window = Cell("breakout_20_10", line_of("VUSA"), bars[0].day, bars[-1].day)
    return rung_regimes.judge(cell.run(window, bars), bars, TEN_K, POUND)


def _declared(bars: Sequence[Bar]) -> Answer:
    """The answer of the rung as the ladder reads it (`RUNG`), over the window's calendar middle."""
    window = Cell("breakout_20_10", line_of("VUSA"), bars[0].day, bars[-1].day)
    return rung_regimes.RUNG.judge(rung.judge(cell.run(window, bars), bars, TEN_K, POUND))[0]


def _priced(rng: random.Random, edge: float, first: int, second: int) -> list[Priced]:
    """Trades of mean `edge` standard deviations: `first` bought before the cut, `second` after."""
    out = []
    for n in range(first + second):
        bought = CUT - timedelta(1 + n) if n < first else CUT + timedelta(n)
        gain = Decimal(str(rng.gauss(edge * SD, SD)))
        days = (bought, bought)
        out.append(Priced(Trade(*days), 1, Decimal(1), 1 + gain, FREE, days, None))
    return out


def _rate(edge: float, cells: int, seed: int = 1) -> float:
    rng = random.Random(seed)  # noqa: S311 - a repeatable test sample, not a secret
    passes = [
        rung_regimes.apart(KEY, _priced(rng, edge, PER_WINDOW, PER_WINDOW), CUT).passed
        for _ in range(cells)
    ]
    return sum(passes) / cells


def _proven() -> None:
    """The rung's proof alone; any broken copy of the rung makes it fail."""
    for seed in range(3):
        edge = _cell(_walk(seed, 0.008, days=10_000))
        assert edge.passed and edge.first.passed and edge.second.passed, (seed, edge.answer)
        assert _declared(_walk(seed, 0.008, days=10_000)) is Answer.PASS, seed
        assert edge.key == cell.key(edge.first.key.cell, _walk(seed, 0.008, days=10_000)).rung(
            rung_regimes.__name__
        )
        #: an edge in one window alone is a stretch's luck: it does not pass
        one = _cell(_walk(seed, 0.008, 0, days=5000))
        assert one.first.passed and not one.second.passed and not one.passed, seed
        assert _declared(_walk(seed, 0.008, 0, days=5000)) is not Answer.PASS, seed
    rng = random.Random(7)  # noqa: S311 - a repeatable test sample, not a secret
    noise = [rung_regimes.apart(KEY, _priced(rng, 0, 40, 40), CUT) for _ in range(500)]
    windows = sum(r.first.passed + r.second.passed for r in noise)
    both = sum(r.passed for r in noise)
    #: a 99.9% interval about 1000 windows at the stated rate, and about 500 cells at its square
    sigma = (1000 * CHANCE * (1 - CHANCE)) ** 0.5
    assert abs(windows - 1000 * CHANCE) <= 3.3 * sigma, windows
    assert both <= 3, both  #: expected 500 * 0.0264 ** 2 = 0.35
    curve = [_rate(e, 100) for e in (0, 0.25, 0.5, 1.0)]
    #: recorded: 0.00, 0.08, 0.77, 1.00 at 0, 0.25, 0.5 and 1 spreads of edge
    assert curve[0] <= 0.05 and curve[-1] >= 0.95 and curve == sorted(curve), curve


def test_the_rung_is_proven_alone() -> None:
    _proven()


def test_a_broken_copy_of_the_rung_is_caught(monkeypatch: pytest.MonkeyPatch) -> None:
    #: either window enough, and the decision inverted: each fails the proof
    for broken in (max, lambda a, b: Answer.FAIL if min(a, b) is Answer.PASS else Answer.PASS):
        monkeypatch.setattr(rung_regimes, "decide", broken)
        with pytest.raises(AssertionError):
            _proven()


def test_a_window_too_thin_holds_the_whole_at_thin_and_a_cut_is_two_windows() -> None:
    rng = random.Random(3)  # noqa: S311 - a repeatable test sample, not a secret
    thin = rung_regimes.apart(KEY, _priced(rng, 1.0, 40, 10), CUT)
    assert thin.first.passed and thin.second.answer is Answer.THIN and thin.answer is Answer.THIN
    assert thin.first.key != thin.second.key != thin.key
    assert len(thin.first.trades) == 40 and len(thin.second.trades) == 10
    assert rung.MIN_TRADES <= PER_WINDOW
    short = _walk(0, 0)[:1]
    with pytest.raises(ValueError, match="two windows"):
        _cell(short)


def test_a_line_whose_bars_end_before_the_set_end_answers_thin_cut_at_its_own_last_bar() -> None:
    bars = _walk(0, 0.008, days=300)
    window = Cell("breakout_20_10", line_of("VUSA"), bars[0].day, bars[-1].day + timedelta(20_000))
    first = rung.judge(cell.run(window, bars), bars, TEN_K, POUND)
    answer, words = rung_regimes.RUNG.judge(first, bars, POUND)
    assert answer is Answer.THIN, words
    assert str(bars[0].day + (bars[-1].day - bars[0].day) / 2) in words


def test_known_answer_thirty_trades_a_window_worked_by_hand() -> None:
    #: first window: 15 gains of +2% and 15 of 0, mean 1%, spread 1% * sqrt(30/29), so t = sqrt(29)
    #: = 5.385: PASS. second window: 15 of +1% and 15 of -1%, mean 0, t = 0: FAIL. A trade bought on
    #: the cut day itself is the second window's: the whole is the least, FAIL
    def priced(gains: list[str], start: date) -> list[Priced]:
        days = [(start + timedelta(n),) * 2 for n in range(len(gains))]
        return [
            Priced(Trade(*d), 1, Decimal(1), 1 + Decimal(g), FREE, d, None)
            for g, d in zip(gains, days, strict=True)
        ]

    won = priced(["0.02", "0"] * 15, CUT - timedelta(60))
    flat = priced(["0.01", "-0.01"] * 15, CUT)
    done = rung_regimes.apart(KEY, [*won, *flat], CUT)
    assert (len(done.first.trades), len(done.second.trades)) == (30, 30)
    assert abs(done.first.t - Decimal(29).sqrt()) < Decimal("1e-9") and done.second.t == 0  # type: ignore[operator]
    assert (done.first.answer, done.second.answer, done.answer) == (
        Answer.PASS,
        Answer.FAIL,
        Answer.FAIL,
    )


def test_a_true_edge_whose_halves_are_each_short_of_two_errors_is_doubt_never_fail() -> None:
    #: O314: a t=3 edge over 60 trades is about 2.1 errors a window of 30, and the raw answers
    #: failed two in three; `windowed` FAILS a window only where it bled, read alike by `apart` and
    #: the ladder's `RUNG`, and PASSES exactly where both raw answers do (noise passes no more
    #: often). An edge in one window alone, nothing in the other, still FAILS about half the time
    rng = random.Random(13)  # noqa: S311 - a repeatable test sample, not a secret
    whole = Key(
        Cell("breakout_20_10", line_of("VUSA"), CUT - timedelta(500), CUT + timedelta(500)),
        "tape",
        "data",
    )
    edge, failed = 3 / 60**0.5, []
    for first, second in ((edge, edge), (2 * edge, 0.0)):
        said = []
        for _ in range(300):
            priced = (*_priced(rng, first, 30, 0), *_priced(rng, second, 0, 30))
            split = rung_regimes.apart(whole, priced, CUT)
            assert rung_regimes.RUNG.judge(rung.verdict(whole, priced))[0] is split.answer
            raw = min(split.first.answer, split.second.answer)
            assert (split.answer is Answer.PASS) is (raw is Answer.PASS), split
            said.append(split.answer)
        failed.append(said.count(Answer.FAIL))
    assert failed[0] <= 15 and failed[1] >= 120, failed  #: raw: 213 and 295 of 300


def test_power_case_a_real_edge_over_sixty_trades_is_never_failed_by_the_weather() -> None:
    #: a t=3 edge over 60 trades is about 2.1 standard errors in each state of 30: a coin toss to
    #: pass both, so a state short of T_PASS is DOUBT (soft, MAX_WEAK); only a state that lost fails
    rng = random.Random(11)  # noqa: S311 - a repeatable test sample, not a secret

    def weathered(edge: float) -> Answer:
        priced = _priced(rng, edge, 30, 30)
        labels = {p.trade.bought: "up" if p.trade.bought < CUT else "down" for p in priced}
        return rung_regimes.by_weather(KEY, priced, labels).answer

    said = [weathered(3 / 60**0.5) for _ in range(300)]
    #: recorded: about a third PASS, the rest DOUBT, none FAIL; a state that lost fails
    assert Answer.FAIL not in said and 0.15 <= said.count(Answer.PASS) / 300 <= 0.6, said
    assert weathered(-1.0) is Answer.FAIL


def test_a_long_only_breakout_with_no_down_day_trades_is_judged_on_its_up_days() -> None:
    #: a breakout buys only in up weather: its down state is left out, never THIN on the whole;
    #: the rung's words say the graded answers it decided on; a state traded in and lost fails
    rng = random.Random(5)  # noqa: S311 - a repeatable test sample, not a secret
    up = _priced(rng, 1.0, 40, 0)
    said = rung_regimes.by_weather(KEY, up, dict.fromkeys((p.trade.bought for p in up), "up"))
    assert said.answer is Answer.PASS and not said.down.trades, said.words()
    assert said.words().startswith("up days PASS on 40 trades, down days none, left out")
    lost = [*up, *_priced(rng, -1.0, 0, 40)]
    labels = {p.trade.bought: "up" if p.trade.bought < CUT else "down" for p in lost}
    assert rung_regimes.by_weather(KEY, lost, labels).answer is Answer.FAIL
