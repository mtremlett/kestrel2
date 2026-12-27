"""The world maker: one seed is one market of ten linked lines whose right answer is planted."""

from __future__ import annotations

import hashlib
import subprocess
import sys

import numpy as np
import pytest
from numpy.typing import NDArray

from lab import judge_book, judge_crash
from lab.judge import OWNER, PLANTED
from lab.worlds import (
    BROKEN,
    DEAD,
    FALSE,
    HISTORY,
    LINES,
    RISE_AT,
    SESSIONS,
    SWING,
    YOUNG,
    CrashMarket,
    Plant,
    StrategyMarket,
    World,
    crash_market,
    make,
    settings_market,
    strategy_market,
)

SEEDS = range(200)
YEAR = np.sqrt(252)


def _measure(plant: Plant, seeds: range = SEEDS) -> dict[str, float]:
    """What the plain arithmetic reads back: the yearly Sharpe a yesterday-sign rule earns in the
    day's own swings, the same for a long-only holder, the link and the swing of the lines."""
    edge, ride, link, swing = [], [], [], []
    for seed in seeds:
        w = make(seed, plant)
        calm = w.swing == w.swing.min()
        z = (w.returns / w.swing)[:, calm]  #: each calm day's move in units of its own swing
        both = calm[:-1] & calm[1:]
        past, now = (w.returns / w.swing)[:, :-1][:, both], (w.returns / w.swing)[:, 1:][:, both]
        edge.append((np.sign(past) * now).mean() * YEAR)
        ride.append(z.mean() * YEAR)
        c = np.corrcoef(z)
        link.append(c[np.triu_indices(LINES, 1)].mean())
        swing.append(z.std())
    return {
        k: float(np.mean(v))
        for k, v in zip(("edge", "ride", "link", "swing"), (edge, ride, link, swing), strict=True)
    }


def test_a_planted_edge_comes_back_as_planted_and_one_seed_is_one_market() -> None:
    """The same seed is the same market to the last price, another seed another."""
    one, again, other = make(7, Plant(1.0)), make(7, Plant(1.0)), make(8, Plant(1.0))
    assert one.returns.shape == (LINES, SESSIONS)
    assert np.array_equal(one.returns, again.returns) and not np.array_equal(
        one.returns, other.returns
    )


def test_every_kind_of_market_comes_back_as_planted_over_many_seeds() -> None:
    """PF01 the same seed is the same market in another process; PF02 over 200 seeds each planted
    Sharpe, the ten lines' link and the swings read back as planted; PF03 a world planted with
    half the edge it claims is caught."""
    one = make(7, Plant(1.0))
    code = "from lab.worlds import Plant, make; import hashlib; print(hashlib.sha256("
    code += "make(7, Plant(1.0)).returns.tobytes()).hexdigest())"
    other_process = subprocess.run(  # noqa: S603 - our own interpreter and a fixed program
        [sys.executable, "-c", code], capture_output=True, text=True, check=True, timeout=300
    ).stdout.strip()
    assert other_process == hashlib.sha256(one.returns.tobytes()).hexdigest()
    for sharpe in (1.0, 0.7, 0.4):
        got = _measure(Plant(sharpe))
        assert got["edge"] == pytest.approx(sharpe, abs=0.05 * sharpe)
        assert got["ride"] == pytest.approx(0, abs=0.03)
        assert got["link"] == pytest.approx(0.5, abs=0.02)
        assert got["swing"] == pytest.approx(1.0, abs=0.01)
    assert _measure(Plant(None))["edge"] == pytest.approx(0, abs=0.03)
    assert _measure(Plant(None, ride=True))["ride"] == pytest.approx(0.4, abs=0.03)
    claimed = _measure(Plant(0.5))["edge"]  #: a market made with half of the edge it claims
    assert claimed == pytest.approx(0.5, abs=0.03) and claimed != pytest.approx(1.0, abs=0.05)


def _found(w: World) -> set[str]:
    """Each fault the plain arithmetic finds: a price that left its move, five sessions that lost
    70%, a line whose last hundred moves are all nothing."""
    step = np.diff(np.log(w.prices), axis=1) - w.returns[:, 1:]
    five = np.cumsum(w.returns, axis=1)
    seen = {
        "pence": (abs(step) > np.log(20)).any(),
        "fall": (five[:, :-5] - five[:, 5:] > 1.0).any(),
        "died": (w.returns[:, -100:] == 0).all(axis=1).any(),
    }
    return {fault for fault, yes in seen.items() if yes}


def _unfound(markets: dict[str, World]) -> list[str]:
    """Each market whose own fault is not found, or where another fault is: named."""
    return [f for f, w in markets.items() if _found(w) != ({f} & set(BROKEN))]


def test_a_pence_day_a_true_fall_and_a_dead_line_each_stand_in_their_own_market() -> None:
    """One fault a market, found again in its own market and no other; one left out is named, and
    each has its row in the judge's table."""
    assert set(BROKEN) <= set(PLANTED) and all(OWNER[f] for f in BROKEN)
    for seed in range(20):
        markets = {f: make(seed, Plant(None, fault=f)) for f in BROKEN}
        markets["none"] = make(seed, Plant(None))
        assert _unfound(markets) == []
        assert _unfound({**markets, "died": markets["none"]}) == ["died"]
        assert np.array_equal(markets["pence"].returns, markets["none"].returns)
    with pytest.raises(ValueError, match="alone in its market"):
        Plant(1.0, fault="died")


def _gaps(w: World) -> set[str]:
    """Each history fault the plain arithmetic finds in the prices left out (NaN): a line missing
    on the first day while others are not, a gap that starts after a price for some lines, for all
    lines on a middle day, on the first day or on the last."""
    out = np.isnan(w.prices)
    lines = out.sum(axis=0)
    starts = out[:, 1:-1] & ~out[:, :-2]
    seen = {
        "young": 0 < lines[0] < LINES,
        "missing": (starts.any(axis=0) & (lines[1:-1] < LINES)).any(),
        "short": lines[-1] == LINES,
        "late": lines[0] == LINES,
        "holed": (lines[1:-1] == LINES).any(),
    }
    return {fault for fault, yes in seen.items() if yes}


def test_each_planted_fault_is_in_its_own_market_and_in_no_other() -> None:
    """PF09 the market's own history a session short, late or holed, a line too new, sessions
    missing: each found in its own market and no other; one left out is named."""
    assert set(HISTORY) <= set(PLANTED) and all(OWNER[f] for f in HISTORY)
    for seed in range(20):
        markets = {f: make(seed, Plant(None, fault=f)) for f in (*BROKEN, *HISTORY)}
        markets["none"] = make(seed, Plant(None))
        wrong = [f for f, w in markets.items() if _gaps(w) != ({f} & set(HISTORY))]
        assert wrong == []
        markets["late"] = markets["none"]
        assert [f for f, w in markets.items() if _gaps(w) != ({f} & set(HISTORY))] == ["late"]
        assert np.isnan(markets["young"].prices[3]).sum() == SESSIONS - YOUNG
    with pytest.raises(ValueError, match="alone in its market"):
        Plant(1.0, fault="late")


def _false(worlds: list[World]) -> set[str]:
    """Each false edge the plain arithmetic finds over twenty seeds, on the calm days in units of
    their swing: a yesterday-sign rule paying in the first fifteen years and not in the last five;
    tomorrow's sign paying yesterday's move more than yesterday's sign pays today's; every pair of
    lines the same; gains on nearly every day and one day in fifty a loss of many swings."""
    got = np.zeros((len(worlds), 6))
    for i, w in enumerate(worlds):
        calm = w.swing == w.swing.min()
        z, pair = w.returns / w.swing, calm[:-1] & calm[1:]
        back = np.sign(z[:, :-1]) * z[:, 1:] * YEAR  #: what yesterday's sign earns today
        ahead = z[:, :-1] * np.sign(z[:, 1:]) * YEAR  #: what tomorrow's sign earns yesterday
        old = pair & (np.arange(len(pair)) < DEAD)
        got[i] = (
            back[:, old].mean(),
            back[:, pair & ~old].mean(),
            ahead[:, pair].mean() - back[:, pair].mean(),
            np.corrcoef(w.returns).min(),
            (z[:, calm] > 0).mean(),
            z[:, calm].min(),
        )
    first, last, early, link, wins, worst = got.mean(axis=0)
    seen = {
        "dead": first > 1.2 and last < first / 2,
        "early": early > 0.3,
        "copies": link > 0.99,
        "rare": wins > 0.9 and worst < -5,
    }
    return {fault for fault, yes in seen.items() if yes}


def test_each_false_edge_is_in_its_own_market_and_in_no_other() -> None:
    """PF10 ten copies of one line, PF11 an edge dead for five years, PF12 an edge paid the day
    before it can be had, PF13 small steady gains with a rare large loss and no edge: each found
    in its own market and no other, each with its row in the judge's table; a left out is named."""
    assert set(FALSE) <= set(PLANTED) and all(OWNER[f] for f in FALSE)
    plants = {f: Plant(None, fault=f) for f in (*FALSE, *BROKEN, *HISTORY)}
    markets = {f: [make(s, p) for s in range(20)] for f, p in plants.items()}
    markets |= {
        k: [make(s, p) for s in range(20)]
        for k, p in {"none": Plant(None), "edge": Plant(1.0)}.items()
    }
    assert [f for f, w in markets.items() if _false(w) != ({f} & set(FALSE))] == []
    markets["copies"] = markets["none"]
    assert [f for f, w in markets.items() if _false(w) != ({f} & set(FALSE))] == ["copies"]
    rare = _measure(Plant(None, fault="rare"), range(20))
    assert rare["ride"] == pytest.approx(0, abs=0.1) and rare["edge"] == pytest.approx(0, abs=0.1)
    with pytest.raises(ValueError, match="alone in its market"):
        Plant(1.0, fault="rare")


def test_the_two_falls_are_in_the_market() -> None:
    """The 2008 and the 2020 falls: every window loses a third, on every seed."""
    for seed in SEEDS:
        w: World = make(seed, Plant(None))
        for first, last in w.falls:
            assert np.exp(w.returns[:, first:last].mean(axis=0).sum()) < 0.67
    with pytest.raises(ValueError, match="never both"):
        Plant(1.0, ride=True)


#: what real shares have shown (single shares and their equal-weight basket, 1990-2025:
#: S&P 500 members' daily std 1-3%, volatility clustering 0.1-0.35 in |move|, the worst year of
#: 2008 -35% to -75%, any two shares' daily correlation 0.2-0.7).
REAL = {"move": (0.008, 0.03), "bunch": (0.10, 0.35), "fall": (-0.75, -0.35), "link": (0.2, 0.7)}


def _read(returns: NDArray[np.float64]) -> dict[str, float]:
    """A day's move (std), how rough days bunch (lag-1 correlation of |move|), the basket's worst
    250-session fall and the mean correlation of two lines."""
    a = np.abs(returns)
    bunch = np.mean([np.corrcoef(x[:-1], x[1:])[0, 1] for x in a])
    basket = np.cumsum(returns.mean(axis=0))
    fall = float(np.exp(basket[250:] - basket[:-250]).min() - 1)
    link = np.corrcoef(returns)[np.triu_indices(LINES, 1)].mean()
    return {"move": float(returns.std()), "bunch": float(bunch), "fall": fall, "link": float(link)}


def _outside(scale: float) -> list[str]:
    """Each figure, on any of 200 seeds, outside the range real shares have shown."""
    out: set[str] = set()
    for seed in SEEDS:
        read = _read(make(seed, Plant(None)).returns * scale)
        out |= {k for k, (lo, hi) in REAL.items() if not lo <= read[k] <= hi}
    return sorted(out)


def test_the_lines_swing_and_move_together_inside_the_range_of_real_shares() -> None:
    """Over 200 seeds each figure is in its range; a market made twice as calm is caught."""
    assert _outside(1.0) == []
    assert _outside(0.5) == ["fall", "move"]  #: its moves and its worst fall both halve


def _digest(figures: NDArray[np.float64]) -> str:
    """The first sixteen hex figures of the sha256 of the array to five places (a machine's last bit
    of an exp is its own)."""
    return hashlib.sha256(np.round(figures, 5).tobytes()).hexdigest()[:16]


def test_a_market_given_years_swings_and_a_cash_rate_keeps_its_edge_and_one_given_none_is_unchanged() -> (  # noqa: E501 - the card's own check name
    None
):
    """Given none, the very market (the plain call and the stated defaults match to the byte);
    given sixteen years, tripled swings and a cash rate, the days, their size and the edge above
    cash are as asked."""
    plain = make(3, Plant(1.0))
    same = make(3, Plant(1.0, years=20, swings=1.0, cash=0.0))
    assert plain.returns.tobytes() == same.returns.tobytes()
    assert plain.prices.tobytes() == same.prices.tobytes()
    before = ("92d20d5adb3cd4c0", "d3fd168ddc3df577")  #: taken from the market before the knobs
    assert (_digest(plain.returns), _digest(plain.prices)) == before
    assert make(3, Plant(None, fault="pence")).prices.shape == (LINES, SESSIONS)
    paid = make(3, Plant(1.0, years=16, swings=3.0, cash=0.04)).returns
    unpaid = make(3, Plant(1.0, years=16, swings=3.0)).returns
    assert np.allclose(paid - unpaid, 0.04 / 252, rtol=0, atol=1e-12)  #: every line, every day
    edges = []
    for seed in range(60):
        w = make(seed, Plant(1.0, years=16, swings=3.0, cash=0.04))
        assert w.returns.shape == (LINES, 16 * 252)
        calm = w.swing == w.swing.min()
        assert w.swing.min() == pytest.approx(0.03)
        z = ((w.returns - 0.04 / 252) / w.swing)[:, calm]
        past, now = z[:, :-1], z[:, 1:]
        edges.append((np.sign(past) * now).mean() * YEAR)
    assert float(np.mean(edges)) == pytest.approx(1.0, abs=0.15)


def _sharpe(gains: NDArray[np.float64]) -> NDArray[np.float64]:
    """Each row's yearly Sharpe over its columns."""
    return np.asarray(gains.mean(axis=-1) / gains.std(axis=-1) * YEAR)


def test_a_market_of_ten_settings_holds_its_edge_where_it_was_planted_and_older_markets_do_not_move() -> (  # noqa: E501 - the card's own check name
    None
):
    """Over 20 seeds: none asked is the very market it was; 'none' has no edge on any setting yet
    the best of ten looks good on the whole history; 'stretch' pays its settings and no other;
    'change' pays one setting before half-way and another after."""
    assert (_digest(make(3, Plant(1.0)).returns), _digest(make(3, Plant(1.0)).prices)) == (
        "92d20d5adb3cd4c0",
        "d3fd168ddc3df577",
    )
    with pytest.raises(ValueError, match="sideways"):
        settings_market(1, "sideways")
    runs = {k: [settings_market(s, k) for s in range(20)] for k in ("none", "stretch", "change")}
    assert np.array_equal(runs["none"][4].gains, settings_market(4, "none").gains)
    assert runs["none"][0].gains.shape == (10, SESSIONS)
    whole = np.array([_sharpe(m.gains) for m in runs["none"]])
    assert abs(whole.mean()) < 0.1 and whole.max(axis=1).mean() > whole.mean() + 0.2
    stretch = runs["stretch"][0].before
    assert stretch == runs["stretch"][0].after and len(stretch) == 3
    paid = np.array([_sharpe(m.gains) for m in runs["stretch"]])
    others = [i for i in range(10) if i not in stretch]
    assert paid[:, list(stretch)].mean() == pytest.approx(0.8, abs=0.1)
    assert abs(paid[:, others].mean()) < 0.1
    cut = runs["change"][0].change
    assert cut == SESSIONS // 2 and runs["change"][0].before != runs["change"][0].after
    for m in runs["change"]:
        assert m.change == cut and len(m.before) == len(m.after) == 1
    first = np.array([_sharpe(m.gains[:, :cut]) for m in runs["change"]])
    last = np.array([_sharpe(m.gains[:, cut:]) for m in runs["change"]])
    (b,), (a,) = runs["change"][0].before, runs["change"][0].after
    assert first[:, b].mean() > 1.5 and abs(last[:, b].mean()) < 0.5
    assert last[:, a].mean() > 1.5 and abs(first[:, a].mean()) < 0.5


def _slope(m: StrategyMarket) -> float:
    """The book's days on the market's: the slope the plain arithmetic reads back."""
    return float(np.cov(m.book, m.market)[0, 1] / m.market.var(ddof=1))


def _own_sharpe(m: StrategyMarket) -> float:
    """The yearly Sharpe of a yesterday-sign rule on the book's own noise, the link taken out."""
    g = (m.book - 0.5 * m.market) / (0.5 * SWING)
    return float((np.sign(g[:-1]) * g[1:]).mean() * YEAR)


def test_a_planted_strategys_link_to_the_market_is_read_back_and_an_early_rise_stands_before_it_joins() -> (  # noqa: E501 - the card's own check name
    None
):
    """Over 20 seeds: a named link is the slope of the book on the market within a tenth, the
    lines held are the market itself, a true edge stays beside its link, a rise stands wholly
    before the first judged day, and asked for none of it every older market is the same."""
    for link in (0.3, 1.0, 2.0):
        reads = [_slope(strategy_market(s, link)) for s in range(20)]
        assert float(np.mean(reads)) == pytest.approx(link, abs=0.1)
    own = strategy_market(5, None)
    assert np.array_equal(own.book, own.market) and _slope(own) == pytest.approx(1.0)
    with pytest.raises(ValueError, match="own lines"):
        strategy_market(5, None, edge=1.0)
    for edge in (None, 1.0):
        paid = [strategy_market(s, 0.5, edge=edge) for s in range(20)]
        assert float(np.mean([_slope(m) for m in paid])) == pytest.approx(0.5, abs=0.1)
        assert float(np.mean([_own_sharpe(m) for m in paid])) == pytest.approx(edge or 0.0, abs=0.3)
    cut = [strategy_market(s, 0.5, rise=-0.4).lines for s in range(20)]
    for s, lines in enumerate(cut):
        base = strategy_market(s, 0.5).lines
        assert lines[3, :RISE_AT].sum() == pytest.approx(np.log(0.6))
        assert np.array_equal(lines[3, RISE_AT:], base[3, RISE_AT:])
        assert np.array_equal(np.delete(lines, 3, axis=0), np.delete(base, 3, axis=0))
    assert (_digest(make(3, Plant(1.0)).returns), _digest(make(3, Plant(1.0)).prices)) == (
        "92d20d5adb3cd4c0",
        "d3fd168ddc3df577",
    )


def _fall(m: object, capital: int = 10_000_000) -> judge_crash.Fall | judge_crash.Untested:
    """The crash judge's own reading of a planted crash market's book."""
    assert isinstance(m, CrashMarket)
    equity = tuple(int(round(capital * e)) for e in np.exp(np.cumsum(m.book)))
    book = judge_book.Book(equity, np.diff(np.log(equity), prepend=np.log(capital)))
    crash = judge_crash.Crash("planted", *m.crash)
    return judge_crash.falls(book, capital, [crash], m.trading_from, 0)[0]


def test_a_planted_crash_costs_what_it_was_asked_to_and_a_late_strategy_holds_nothing_in_it() -> (  # noqa: E501 - the card's own check name
    None
):
    """Over 20 seeds: a crash asked for at 15% and 25% costs that much within half a point, the gap
    falls on one night, a late strategy holds nothing in the crash and is untested, and every older
    market is the same."""
    for cost in (0.15, 0.25):
        for s in range(20):
            m = crash_market(s, cost)
            fall = _fall(m)
            assert isinstance(fall, judge_crash.Fall) and fall.share == pytest.approx(
                cost, abs=0.005
            )
            assert m.gap_night is None
    plain, gapped = crash_market(3, 0.15), crash_market(3, 0.15, gap=0.1)
    moved = np.flatnonzero(plain.book != gapped.book)
    assert moved.tolist() == [gapped.gap_night]
    assert gapped.book[moved[0]] == pytest.approx(np.log(0.9))
    for s in range(20):
        late = crash_market(s, 0.25, late=True)
        assert not late.book[: late.trading_from].any() and late.trading_from > late.crash[1]
        assert isinstance(_fall(late), judge_crash.Untested)
    assert _digest(make(3, Plant(1.0)).returns) == "92d20d5adb3cd4c0"
