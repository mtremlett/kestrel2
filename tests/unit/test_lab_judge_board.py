"""The board's files: settings and marks dated before a strategy's first run (LAD-01)."""

from __future__ import annotations

from datetime import date

import pytest

from lab import judge_board as jb
from lab import judge_rung_costs, judge_rung_luck

RAN = date(2026, 12, 14)


def _file(day: date) -> dict[str, jb.Filed]:
    return {
        "trend blend": jb.Filed(
            "trend blend", day, (("lag", 21.0),), (("costs", (("floor", 0.0),)),)
        )
    }


def test_a_strategys_file_dated_after_its_first_run_is_refused() -> None:
    """Dated before the run: accepted. On or after it, or missing: refused with the name."""
    first = {"trend blend": RAN}
    early = _file(date(2026, 12, 13))
    assert jb.accept(early, first) == early
    for late in (RAN, date(2026, 12, 15)):
        with pytest.raises(jb.Refused, match="trend blend: file dated"):
            jb.accept(_file(late), first)
    with pytest.raises(jb.Refused, match="trend blend: no settings"):
        jb.accept({}, first)


def test_the_board_judges_each_strategy_on_prices_read_through_the_one_door_and_dates_its_row(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Each row is that strategy's own holdings, every standing rung's answer and its day."""
    from datetime import timedelta
    from decimal import Decimal

    import numpy as np

    from desk.store import Bar
    from lab import judge_strategies, universe

    everything = lambda c: np.full(c.shape, 900, dtype=np.int64)  # noqa: E731
    nothing = lambda c: np.zeros(c.shape, dtype=np.int64)  # noqa: E731
    both = {"all in": everything, "idle": nothing}
    monkeypatch.setattr(judge_strategies, "THE_FOUR", both)
    monkeypatch.setattr(jb, "THE_FOUR", both)
    lines = universe.UNIVERSE[:10]
    asked: list[str] = []
    days = [d for d in (date(2024, 1, 1) + timedelta(n) for n in range(420)) if d.weekday() < 5]

    def door(line: object) -> list[Bar]:
        asked.append(str(line))
        return [Bar(d, *(Decimal(10000 + 20 * i),) * 4, 0) for i, d in enumerate(days)]

    got = jb.rows(door, lines, RAN)
    assert len(asked) == 10
    assert got[0].startswith("all in: costs yes (floor 0.0)") and got[0].endswith(f"judged {RAN}")
    assert got[1].startswith("idle: costs no (floor 0.0)") and got[1].endswith(f"judged {RAN}")
    assert all("landed but not asked: walk" in g and "no verdict yet" in g for g in got[:2])


def test_a_new_rung_adds_its_column_without_judging_the_older_ones_again(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A second rung joins a judged board: only it is asked; the first keeps answer and day."""
    from lab import judge

    both = {"all in": 1, "idle": 2}
    old, new = date(2026, 12, 13), date(2026, 12, 14)
    second = judge.Rung("second", (("k", 1.0),), judge_rung_costs.COSTS.judge)
    asked: list[tuple[str, str]] = []

    def ask(strategy: str, rung: judge.Rung) -> bool:
        asked.append((strategy, rung.name))
        return strategy == "all in"

    board = jb
    monkeypatch.setattr(board, "THE_FOUR", both)
    first = board.extend({}, (judge_rung_costs.COSTS,), ask, old)
    assert asked == [("all in", "costs"), ("idle", "costs")]
    asked.clear()
    got = board.extend(first, (judge_rung_costs.COSTS, second), ask, new)
    assert asked == [("all in", "second"), ("idle", "second")]
    assert got["all in"]["costs"] == board.Cell(True, old)
    assert got["idle"]["costs"] == board.Cell(False, old)
    assert got["idle"]["second"] == board.Cell(False, new)


def test_the_command_prints_the_four_strategies_scores_from_settings_filed_before_the_run_and_names_a_missing_fund() -> (  # noqa: E501 - the card names this check
    None
):
    """Ten funds starting on different days: four rows from the last first day, figures equal to
    the costs read by itself; a missing fund, a holed session, a run on the file's day: refused."""
    from datetime import timedelta
    from decimal import Decimal

    import numpy as np

    from desk.lines import TAG, Line
    from desk.store import Bar
    from lab import judge, judge_book, judge_costs
    from lab.judge_strategies import THE_FOUR, held

    lines = jb.funds()
    days = [d for d in (date(2024, 1, 1) + timedelta(n) for n in range(520)) if d.weekday() < 5]
    first = {ln.symbol: 3 * i for i, ln in enumerate(lines)}  # staggered starts, the last latest

    def door(line: object) -> list[Bar]:
        i = first[line.symbol.removesuffix(TAG)]  # type: ignore[attr-defined]
        return [
            Bar(d, *(Decimal(10000 + 20 * k + 3 * (k % 7)),) * 4, 0)
            for k, d in enumerate(days)
            if k >= i
        ]

    run = date(2026, 12, 14)
    got = jb.command(door, run)
    assert len(got) == 5 and got[4].startswith("holding US shares: ")
    closes = np.array(
        [[round(float(b.close) * 100) for b in door(ln) if b.day >= days[27]] for ln in lines]
    ).T
    for name, line in zip(THE_FOUR, got, strict=False):
        read = judge_costs.read(closes, held(name, closes), judge.CAPITAL, judge_book.Costs())
        assert line.startswith(f"{name}: ") and line.endswith(f"judged {run}")
        assert jb._figures(read, len(closes)) in line

    def refusing(ln: Line) -> list[Bar]:
        if ln.symbol == lines[3].symbol + TAG:
            raise ValueError("no such line")
        return door(ln)

    with pytest.raises(jb.Refused, match=f"not held: {lines[3].symbol}"):
        jb.command(refusing, run)
    with pytest.raises(jb.Refused, match=f"{lines[5].symbol}{TAG}: lacks 1 sessions"):
        jb.command(
            lambda ln: door(ln)[:60] + door(ln)[61:]
            if ln.symbol == lines[5].symbol + TAG
            else door(ln),
            run,
        )
    with pytest.raises(jb.Refused, match="file dated 2026-12-13"):
        jb.command(door, jb.FILED)


def test_a_setting_or_mark_changed_after_its_file_is_refused_by_name_and_growth_is_shown_compounded(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The file is plain figures: a look-back or a mark changed since is refused by name with no
    row; the settings on main pass; capital doubling in two years reads 41.42% a year."""
    from lab import judge, judge_costs, judge_strategies

    jb.agree(jb.filed(), jb.live())
    with monkeypatch.context() as m:
        m.setattr(judge_strategies, "BLEND", (22, 63, 252))
        with pytest.raises(jb.Refused, match="trend blend: setting blend 21 is None, filed 21.0"):
            jb.command(lambda _: [], date(2026, 12, 14))
    with monkeypatch.context() as m:
        m.setattr(
            judge,
            "WRITTEN",
            (judge.Rung("costs", (("floor", 1.0),), judge_rung_costs.COSTS.judge),),
        )
        with pytest.raises(jb.Refused, match="costs mark floor is 1.0, filed 0.0"):
            jb.command(lambda _: [], date(2026, 12, 14))
    with monkeypatch.context() as m:
        m.setattr(judge_strategies, "RANK", (63, 63, 126, 252))
        with pytest.raises(jb.Refused, match="setting rank 63 is 63.0, filed 63.0"):
            jb.command(lambda _: [], date(2026, 12, 14))
    with monkeypatch.context() as m:
        extra = judge.Rung("extra", (), judge_rung_costs.COSTS.judge)
        m.setattr(judge, "WRITTEN", (*judge.WRITTEN, extra))
        with pytest.raises(jb.Refused, match="rung extra is 0.0, filed None"):
            jb.command(lambda _: [], date(2026, 12, 14))
    days = 2 * 252
    read = judge_costs.Read(judge.CAPITAL / days, 0.0, 0.0)  # doubles the capital in two years
    assert jb.compounded(read, days) == pytest.approx(2**0.5 - 1)
    assert "compounded 41.42%" in jb._figures(read, days)


def test_the_command_scores_dividends_in_refuses_a_fund_without_them_and_prints_holding_us_shares() -> (  # noqa: E501 - the card names this check
    None
):
    """A fund flat as traded and rising with its dividends is scored on the rise; one held only as
    traded is refused by name; holding US shares is worked by hand."""
    from datetime import timedelta
    from decimal import Decimal

    from desk.lines import TAG
    from desk.store import Bar

    days = [d for d in (date(2024, 1, 1) + timedelta(n) for n in range(600)) if d.weekday() < 5]
    n = len(days)
    up = [round(100 * 2 ** (k / (n - 1)), 2) for k in range(n)]  # doubles over the days, one year+

    def bars_of(prices: list[float]) -> list[Bar]:
        return [Bar(d, *(Decimal(str(p)),) * 4, 0) for d, p in zip(days, prices, strict=True)]

    def door(ln: object) -> list[Bar]:
        symbol = ln.symbol  # type: ignore[attr-defined]
        if not symbol.endswith(TAG):
            raise AssertionError(f"{symbol}: read as traded, never with dividends")
        return bars_of(up if symbol == "VTI" + TAG else [100.0] * n)

    got = jb.command(door, date(2026, 12, 14))
    # by hand: the price doubles over n-1 sessions, so 252 of them make 2**(252/(n-1)) - 1 = 50.4%,
    # less the one entry cost and the mean-gain compounding; the only fall is that entry cost
    gain, fall = (
        float(x.split("%")[0]) / 100 for x in got[4].split("compounded ")[1].split("fall ")
    )
    assert gain == pytest.approx(2 ** (252 / (n - 1)) - 1, abs=0.01) and 0 <= fall < 0.005
    with pytest.raises(jb.Refused, match=f"not held: EFA{TAG}"):
        jb.command(lambda ln: [] if ln.symbol == "EFA" + TAG else door(ln), date(2026, 12, 14))


def test_the_command_asks_the_luck_rung_of_each_strategys_own_book_with_cash_taken_off(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Through the command, ten years: a strong strategy passes luck, a chance one fails, one that
    holds only the rising cash fund fails (its gain taken off; left in it would pass), one that
    never trades is nothing to judge; the costs answers are the costs rung's own."""
    from datetime import timedelta
    from decimal import Decimal

    import numpy as np

    from desk.lines import TAG
    from desk.store import Bar
    from lab import judge, judge_book, judge_costs, judge_strategies

    def only(line: int) -> object:
        return lambda c: np.where(np.arange(c.shape[1]) == line, 9000, 0) * np.ones(c.shape, int)

    four = {"strong": only(0), "chance": only(1), "cash": only(9), "idle": only(-1)}
    monkeypatch.setattr(judge_strategies, "THE_FOUR", four)
    monkeypatch.setattr(jb, "THE_FOUR", four)
    lines = jb.funds()
    days = [d for d in (date(2010, 1, 1) + timedelta(n) for n in range(3700)) if d.weekday() < 5]
    rng = np.random.default_rng(7)
    drift = [0.0012, 0.0, *[0.0] * 7, 0.0001]
    sd = [0.01] * 9 + [0.001]
    prices = {
        ln.symbol: 100 * np.exp(np.cumsum(rng.normal(m, s, len(days))))
        for ln, m, s in zip(lines, drift, sd, strict=True)
    }

    def door(line: object) -> list[Bar]:
        p = prices[line.symbol.removesuffix(TAG)]  # type: ignore[attr-defined]
        return [Bar(d, *(Decimal(f"{x:.2f}"),) * 4, 0) for d, x in zip(days, p, strict=True)]

    got = dict(zip(four, jb.command(door, date(2026, 12, 14)), strict=False))
    assert "luck yes (mark 3.16)" in got["strong"] and "luck figure" in got["strong"]
    assert "luck no (mark 3.16)" in got["chance"] and "luck no (mark 3.16)" in got["cash"]
    assert "luck: nothing to judge (0 trades held" in got["idle"]
    closes = np.array([[round(float(b.close) * 100) for b in door(ln)] for ln in lines]).T
    for name in four:
        read = judge_costs.read(
            closes, judge_strategies.held(name, closes), judge.CAPITAL, judge_book.Costs()
        )
        assert f"costs {'yes' if read.doubled > 0 else 'no'} (floor" in got[name]
    own = judge_strategies.held("cash", closes)
    raw = judge_book.run(closes, own, judge.CAPITAL, judge_book.Costs())
    assert judge_rung_luck.stands(raw, 2, {"mark": 3.16}) and "luck no" in got["cash"]


def test_a_raised_count_of_tries_raises_the_luck_mark_the_command_judges_at(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Through the command: a strategy whose luck figure passes the 3.16 of one try fails once
    many rules were tried, and its row prints the raised mark."""
    from datetime import timedelta
    from decimal import Decimal

    import numpy as np

    from desk.lines import TAG
    from desk.store import Bar
    from lab import judge, judge_strategies, judge_tries

    strong = lambda c: np.where(np.arange(c.shape[1]) == 0, 9000, 0) * np.ones(c.shape, int)  # noqa: E731
    monkeypatch.setattr(judge_strategies, "THE_FOUR", {"strong": strong})
    monkeypatch.setattr(jb, "THE_FOUR", {"strong": strong})
    monkeypatch.setattr(
        judge, "standing", lambda rungs, _table: rungs
    )  #: the rungs' own faults are other tests
    lines = jb.funds()
    days = [d for d in (date(2010, 1, 1) + timedelta(n) for n in range(1300)) if d.weekday() < 5]
    rng = np.random.default_rng(7)
    prices = {
        ln.symbol: 100 * np.exp(np.cumsum(rng.normal(0.0025 if i == 0 else 0.0, 0.01, len(days))))
        for i, ln in enumerate(lines)
    }

    def door(line: object) -> list[Bar]:
        p = prices[line.symbol.removesuffix(TAG)]  # type: ignore[attr-defined]
        return [Bar(d, *(Decimal(f"{x:.2f}"),) * 4, 0) for d, x in zip(days, p, strict=True)]

    many = [judge_tries.Try("rule", (("n", float(n)),)) for n in range(100_000)]
    raised = jb.command(door, RAN, tries=many)[0]
    mark = judge_tries.mark(100_000)
    figure = float(raised.split("luck figure ")[1].split(" ")[0])
    assert 3.16 <= figure < mark  #: it would pass at one try
    assert (
        f"luck no (mark {mark})" in raised and f"luck figure {figure:.2f} (mark {mark})" in raised
    )


def test_the_command_fails_the_years_of_a_strategy_whose_edge_died_five_years_ago(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Through the command, on the funds' own session dates: a strategy whose gain turned to a
    steady loss five years ago fails its years, one whose gain lasts passes them."""
    from datetime import timedelta
    from decimal import Decimal

    import numpy as np

    from desk.lines import TAG
    from desk.store import Bar
    from lab import judge_strategies

    def only(line: int) -> object:
        return lambda c: np.where(np.arange(c.shape[1]) == line, 9000, 0) * np.ones(c.shape, int)

    four = {"lasting": only(0), "died": only(1)}
    monkeypatch.setattr(judge_strategies, "THE_FOUR", four)
    monkeypatch.setattr(jb, "THE_FOUR", four)
    lines = jb.funds()
    days = [d for d in (date(2006, 1, 1) + timedelta(n) for n in range(5480)) if d.weekday() < 5]
    rng = np.random.default_rng(7)
    cut = sum(d.year < 2016 for d in days)
    prices = {}
    for i, ln in enumerate(lines):
        drift = np.full(len(days), 0.0012 if i == 0 else 0.0)
        if i == 1:
            drift[:cut], drift[cut:] = 0.0012, -0.0015
        prices[ln.symbol] = 100 * np.exp(np.cumsum(rng.normal(drift, 0.01)))

    def door(line: object) -> list[Bar]:
        p = prices[line.symbol.removesuffix(TAG)]  # type: ignore[attr-defined]
        return [Bar(d, *(Decimal(f"{x:.2f}"),) * 4, 0) for d, x in zip(days, p, strict=True)]

    got = dict(zip(four, jb.command(door, date(2026, 12, 14)), strict=False))
    assert "years yes (floor" in got["lasting"] and "years no (floor" in got["died"]


def test_a_rung_that_has_landed_and_is_not_asked_turns_the_board_red_by_its_name() -> None:
    """A rung standing on planted markets and left out is named and blocks a pass; one not built is
    only counted as still to come."""
    from lab import judge, judge_rung_years

    asked = (*judge.WRITTEN, judge_rung_years.YEARS_RUNG)
    run = lambda _: True  # noqa: E731
    landed = frozenset(s.name for s in judge.SIDED)
    got = judge.row("s", asked, asked, run, landed)
    assert "landed but not asked: walk" in got and got.endswith("no verdict yet")
    assert "not asked" not in judge.row("s", asked, asked, run, landed - {"walk"})
