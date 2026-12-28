"""The research list: four published lists' members, kept apart from the twenty trading
lines, and their bars kept through the one store's checks."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_CEILING, Decimal
from pathlib import Path
from statistics import median

import numpy as np
import pytest

from desk import archive, store, venues
from desk import bars as database
from desk.bars import Source
from desk.lines import (
    AWAITED,
    CURRENCY,
    LINES,
    NO_TAX,
    POLLED_LINES,
    POUND,
    STAMP_DUTY,
    STUDIED,
    TAG,
    WATCHED,
    Line,
)
from desk.lines import REFERENCE as DESK_REFERENCE
from desk.store import Bar
from lab import judge_board, judge_traded, universe

DAY = date(2026, 11, 13)


def _ask(line: Line, day: date) -> tuple[Bar, ...]:
    """A clean history, priced by its venue so that two venues' bars can be told apart."""
    base = Decimal(100 if line.venue == "US" else 200)
    days = venues.sessions(line.venue, day - timedelta(120), day - timedelta(1))
    return tuple(
        Bar(d, base + n % 7, base + n % 7 + 1, base + n % 7 - 1, base + n % 7, 1000 + n)
        for n, d in enumerate(days)
    )


@pytest.fixture
def five_shares(monkeypatch: pytest.MonkeyPatch) -> tuple[Line, ...]:
    """A night that keeps five shares with their dividends, not the 500: that every one of them is
    asked for is `test_every_s_and_p_500_share_is_asked_with_its_dividends_added_back`'s."""
    five = universe.SHARES_ADJUSTED[:5]
    monkeypatch.setattr(universe, "SHARES_ADJUSTED", five)
    return five


def test_the_research_list_is_the_six_lists_each_on_its_own_venue() -> None:
    mid, small = universe.MIDCAP400, universe.SMALLCAP600
    parts = (universe.SP500, universe.NASDAQ100, universe.FTSE350, universe.ETFS, mid, small)
    sizes = [len(part) for part in parts]
    assert sizes == [len(set(part)) for part in parts] == [503, 101, 345, 199, 399, 601]
    american = universe.SP500 + universe.NASDAQ100 + universe.ETFS + mid + small + universe.RUSSELL
    assert {(line.venue, line.currency) for line in american} == {("US", "USD")}
    assert {line.venue for line in universe.FTSE350} == {"LSE"}
    #: a London share pays stamp duty on a purchase; no US ticker, share or fund, pays UK tax
    assert {line.uk_tax for line in universe.FTSE350} == {STAMP_DUTY}
    assert {line.uk_tax for line in american} == {NO_TAX}
    dollars = {line.symbol for line in universe.FTSE350 if line.currency == "USD"}
    assert dollars == {"BPCR", "CPG", "MNTN", "RTW"}
    named = [(line.symbol, line.venue) for line in universe.UNIVERSE]
    assert (
        len(named)
        == len(set(named))
        == len(set(american + universe.FTSE350)) + 1 + len(universe.BROADS) + len(AWAITED)
        == 3632
    )
    #: ISF, London's yardstick, is studied so that the store holds LSE/ISF.csv for the ladder
    assert [x.symbol for x in universe.YARDSTICKS] == ["ISF"]
    assert all(re.fullmatch("[A-Z0-9]+(-[A-Z])?", symbol) for symbol, _ in named)


def test_a_ticker_that_is_also_a_trading_line_is_the_masters_own_line() -> None:
    master = {(line.symbol, line.venue): line for line in LINES}
    shared = [line for line in universe.UNIVERSE if (line.symbol, line.venue) in master]
    assert {"AAPL", "MU", "MSTR"} <= {line.symbol for line in shared}
    #: GLD left the master for a London line: research's GLD is a ticker of its own again
    assert ("GLD", "US") not in master and "GLD" in {line.symbol for line in universe.ETFS}
    assert all(line is master[line.symbol, line.venue] for line in shared)
    assert universe._lines("LSE", "AAPL")[0] is not master["AAPL", "US"]


def test_a_watched_ticker_in_the_research_list_is_the_masters_own_line() -> None:
    listed = {(line.symbol, line.venue): line for line in universe.UNIVERSE}
    shared = [line for line in WATCHED if (line.symbol, line.venue) in listed]
    assert "MSFT" in {line.symbol for line in shared}
    assert all(listed[line.symbol, line.venue] is line for line in shared)
    assert listed["MSFT", "US"].isin == "US5949181045"


def test_only_a_fund_built_to_multiply_its_market_is_leveraged_and_says_by_how_much() -> None:
    leveraged = {line: line.factor for line in universe.UNIVERSE if line.factor != 1}
    assert set(leveraged) <= set(universe.ETFS + universe.BROADS + AWAITED)
    assert {line.symbol: times for line, times in leveraged.items()} == {
        **dict.fromkeys(("TQQQ", "SOXL", "UPRO", "SPXL", "TNA", "TECL", "TMF", "UDOW"), 3),
        **dict.fromkeys(("SSO", "QLD", "UWM", "URE", "UBT", "UST", "DDM", "UGL", "AGQ"), 2),
        **dict.fromkeys(("SPXU", "SQQQ"), -3),
        **dict.fromkeys(("TBF", "SH", "PSQ"), -1),
        **{ln.symbol: ln.factor for ln in AWAITED if ln.factor != 1},  # each named in test_lines
    }
    with pytest.raises(ValueError, match="invalid literal"):
        universe._lines("US", "SOXL:")


def test_one_symbol_is_two_companies_so_each_venue_keeps_its_own_series(tmp_path: Path) -> None:
    both = [line for line in universe.UNIVERSE if line.symbol == "BA"]
    assert {line.venue for line in both} == {"US", "LSE"}
    path = tmp_path / database.LIVE
    assert universe.keep(path, DAY, both, _ask) == {}
    closes = {line.venue: database.daily(path, line)[-1].close for line in both}
    assert closes["US"] < 150 < closes["LSE"]


def test_a_yardstick_with_a_missing_day_is_named_and_filled_from_a_second_source(
    tmp_path: Path,
) -> None:
    yard = universe.YARDSTICKS
    whole = _ask(yard[0], DAY)
    lost = whole[40].day

    def holed(line: Line, day: date) -> tuple[Bar, ...]:
        return tuple(b for b in _ask(line, day) if b.day != lost)

    path = tmp_path / database.LIVE
    told = universe.refresh(path, DAY, yard, holed)
    assert told.endswith(f"1 parked; yardstick ISF has no bar on {lost}")
    #: the second source is the old desk's Stooq matrices: London, in pence, only that day wanted
    folder = tmp_path / "matrix"
    folder.mkdir()
    rows = np.array([[float(x) * 100 for x in (b.open, b.high, b.low, b.close, 0)] for b in whole])
    rows[:, 4] = [b.volume for b in whole]
    stamps = [
        int(datetime(b.day.year, b.day.month, b.day.day, tzinfo=UTC).timestamp() * 1000)
        for b in whole
    ]
    np.save(folder / "ISF.UK_1d_ohlcv.npy", rows.T)
    np.save(folder / "ISF.UK_1d_ts.npy", np.array(stamps))
    second = universe.matrix(folder)
    assert second(universe.UNIVERSE[0], DAY) == ()
    assert universe.refresh(path, DAY, yard, holed, second).endswith("0 parked")
    assert lost in {b.day for b in database.daily(path, yard[0])}
    assert database.sources(path, yard[0], database.DAILY)[Source.MATRIX_DAILY] == 1
    #: held in the database, so the next refresh with the archive still short keeps the day
    assert universe.refresh(path, DAY, yard, holed).endswith("0 parked")


def test_a_refused_ticker_is_parked_by_line_and_adds_no_bars_and_the_rest_are_kept(
    tmp_path: Path,
) -> None:
    def refuse_london(line: Line, day: date) -> tuple[Bar, ...]:
        if line.venue == "LSE":
            raise TimeoutError("the archive did not answer")
        return _ask(line, day)

    both = [line for line in universe.UNIVERSE if line.symbol in ("BA", "COST")]
    london = [line for line in both if line.venue == "LSE"]
    assert len(both) == 4
    path = tmp_path / database.LIVE
    assert universe.keep(path, DAY, both, _ask) == {}
    parked = universe.keep(path, DAY, both, refuse_london)
    assert list(parked) == london
    for p in parked.values():
        assert p.day == DAY and p.reason.endswith("TimeoutError: the archive did not answer")
    assert all(len(database.daily(path, line)) > 60 for line in both)  # held from the first run


def test_a_refresh_gives_a_line_with_no_file_one_counts_it_and_adds_nothing_the_second_time(
    tmp_path: Path,
) -> None:
    line = universe.YARDSTICKS
    bars = len(_ask(line[0], DAY))
    path = tmp_path / database.LIVE
    first = universe.refresh(path, DAY, line, _ask)
    assert first == f"research refresh: 1 lines refreshed, {bars} bars added, 0 parked"
    assert universe.refresh(path, DAY, line, _ask).endswith(
        "1 lines refreshed, 0 bars added, 0 parked"
    )


def test_the_nightly_refresh_enters_the_database_and_writes_the_day_and_list(
    tmp_path: Path,
) -> None:
    said = universe.nightly(tmp_path, DAY, (universe.SP500[0],), _ask, noon=lambda _: "noon")
    assert said.startswith("research refresh: 1 lines refreshed")
    assert (tmp_path / database.HISTORY).exists()  # the night's dailies land in the history file
    assert said.endswith("; noon")  # the pound is not held: no gap to name
    ONE = Decimal("1.3")
    days = venues.sessions("US", DAY - timedelta(10), DAY - timedelta(1))
    with database.writing(tmp_path / database.LIVE, Source.ARCHIVE) as opened:
        opened.days(POUND, [Bar(d, ONE, ONE, ONE, ONE, 0) for d in days if d != days[3]])
    gap = universe.nightly(tmp_path, DAY, (universe.SP500[0],), _ask, noon=lambda _: "noon")
    assert gap.endswith(f"; noon; the pound has no rate on 1 sessions, last {days[3]}")
    last = universe.nightly(tmp_path, DAY, (MMM,), _ask, listed=lambda d: f"members {d}")
    assert last.endswith(f"; members {DAY}")  # the members by date are said last
    assert database.daily(tmp_path / database.LIVE, MMM) == _ask(MMM, DAY)
    note = (tmp_path / "grid" / "store" / "REFLECTS.txt").read_text(encoding="utf-8").splitlines()
    sizes = " ".join(f"{k}={len(v)}" for k, v in universe.LISTS.items())
    assert note[:2] == [f"day {DAY}", f"lines 1 {sizes}"]


def test_a_share_left_out_of_the_research_list_still_reads_and_keeps_the_day_it_left(
    tmp_path: Path,
) -> None:
    stays, leaves = universe.SP500[0], universe.SP500[1]
    assert universe.leavers(tmp_path) == {}  # no night yet: nobody has left
    universe.nightly(tmp_path, DAY, (stays, leaves), _ask)
    assert universe.leavers(tmp_path) == {}
    later = DAY + timedelta(3)
    universe.nightly(tmp_path, later, (stays,), _ask)
    name = f"{leaves.venue}:{leaves.symbol}"
    assert universe.leavers(tmp_path) == {name: later}
    universe.nightly(tmp_path, later + timedelta(1), (stays,), _ask)
    assert universe.leavers(tmp_path) == {name: later}  # the day it left is never moved
    assert database.daily(tmp_path / database.LIVE, leaves) == _ask(leaves, DAY)


def test_the_nightly_refresh_keeps_eight_currencies_and_four_us_indexes_as_reference_never_studied(  # noqa: E501
    tmp_path: Path,
) -> None:
    asked: list[str] = []

    def ask(line: Line, day: date) -> tuple[Bar, ...]:
        asked.append(line.symbol)
        if line.symbol == "NOKUSD=X":
            raise ValueError("no such rate")
        return _ask(line, day)

    said = universe.nightly(tmp_path, DAY, (universe.SP500[0],), ask)
    wanted = {
        "EURUSD=X", "JPYUSD=X", "CHFUSD=X", "AUDUSD=X", "CADUSD=X", "NZDUSD=X", "SEKUSD=X",
        "NOKUSD=X", "^VIX", "^VIX3M", "^VVIX", "^GSPC",
    }  # fmt: skip
    assert sorted(wanted - set(asked)) == []
    assert not wanted & {ln.symbol for ln in universe.UNIVERSE}  # never a line to study
    vix = Line("^VIX", "US", "USD", 1)
    assert database.daily(tmp_path / database.LIVE, vix) == _ask(vix, DAY)
    assert "NOKUSD=X" in said  # a refused series is named, the rest kept


def test_the_nasdaq_dow_and_russell_index_closes_are_kept_each_night_and_never_studied(
    tmp_path: Path,
) -> None:
    """RB-727: the index closes the strategy cards name, kept as reference series."""
    asked: list[str] = []

    def ask(line: Line, day: date) -> tuple[Bar, ...]:
        asked.append(line.symbol)
        return _ask(line, day)

    universe.nightly(tmp_path, DAY, (universe.SP500[0],), ask)
    wanted = ["^IXIC", "^NDX", "^DJI", "^RUT"]
    assert [s for s in wanted if s not in asked] == [], "an index not asked of the archive"
    assert not set(wanted) & {ln.symbol for ln in universe.UNIVERSE}  # never a line to study
    for symbol in wanted:
        index = Line(symbol, "US", "USD", 1)
        assert database.daily(tmp_path / database.LIVE, index) == _ask(index, DAY), symbol


@pytest.mark.usefixtures("five_shares")
def test_the_continuous_futures_the_researched_pages_name_are_kept_each_night_and_never_studied(  # noqa: E501
    tmp_path: Path,
) -> None:
    """RB-857 part 5: the free daily futures the researched pages need."""
    asked: dict[str, Line] = {}

    def whole(line: Line, day: date, since: date) -> tuple[Bar, ...]:  # noqa: ARG001
        asked[archive._name(line)] = line  # noqa: SLF001  # the archive's own name for a line
        return tuple(Bar(b.day, b.open, b.high, b.low, b.close, 0) for b in _ask(line, day))

    def ask(line: Line, day: date) -> tuple[Bar, ...]:
        asked[archive._name(line)] = line  # noqa: SLF001
        return _ask(line, day)

    universe.nightly(tmp_path, DAY, (universe.SP500[0],), ask, whole=whole)
    wanted = "ES=F ZN=F GC=F ZS=F 6A=F 6B=F 6C=F 6E=F 6S=F".split()
    missing = [name for name in wanted if name not in asked]
    assert not missing, f"not asked of the archive each night: {' '.join(missing)}"
    kept = {name: asked[name] for name in wanted}
    facts = {name: (ln.venue, ln.currency, ln.leverage) for name, ln in kept.items()}
    assert {n: f for n, f in facts.items() if f != ("US", "USD", 1)} == {}
    empty = [n for n, ln in kept.items() if not database.daily(tmp_path / database.LIVE, ln)]
    assert not empty, f"asked but not kept: {' '.join(empty)}"
    assert not set(kept.values()) & set(universe.UNIVERSE)


MMM = universe.SP500[0]
AT = 60


def _scaled(bar: Bar, by: Decimal | int) -> Bar:
    return replace(
        bar, open=bar.open * by, high=bar.high * by, low=bar.low * by, close=bar.close * by
    )


def _stepped(by: Decimal | int, at: int = AT, bars: tuple[Bar, ...] | None = None) -> list[Bar]:
    """A history whose every price from bar `at` on is `by` times what it was."""
    bars = _ask(MMM, DAY) if bars is None else bars
    return [bar if n < at else _scaled(bar, by) for n, bar in enumerate(bars)]


def _read(tmp_path: Path, bars: list[Bar], line: Line = MMM) -> universe.History:
    path = tmp_path / database.LIVE
    database.files(path)[database.DAILY].unlink(missing_ok=True)  # it never deletes a bar
    parked = universe.keep(path, DAY, [line], lambda *_: tuple(bars))
    read = universe.read(path, line)  # the one door
    #: research's rule loosens nothing: the store parks the ticker for every move it finds
    assert list(parked) == ([line] if read.moves or read.rescaled else [])
    assert all(f"{day} moved" in parked[line].reason for day in read.moves + read.rescaled)
    return read


def _faults(bars: list[Bar]) -> list[str]:
    return [f.what for f in store.judge(MMM, bars, DAY)[1]]


def _heavy(bars: list[Bar], at: int = AT) -> int:
    """The fewest shares that make bar `at` heavy trading: 2.5 times its usual value traded."""
    usual = median(bar.close * bar.volume for bar in bars[max(0, at - 20) : at])
    return int((Decimal("2.5") * usual / bars[at].close).to_integral_value(ROUND_CEILING))


def test_a_clean_ticker_is_read_whole_with_no_move(tmp_path: Path) -> None:
    bars = list(_ask(MMM, DAY))
    assert _read(tmp_path, bars) == universe.History(tuple(bars), (), ())


@pytest.mark.parametrize("at", [1, 30, AT], ids=["the second bar", "early", "late"])
def test_a_fall_wholly_overnight_on_ordinary_trading_is_a_change_of_scale(
    tmp_path: Path, at: int
) -> None:
    """A split the archive did not adjust, a demerger, a special payment: research reads the
    longer run of bars, before it or after. The same fall in heavy trading is the market's."""
    bars = _stepped(Decimal("0.5"), at)
    bars[: AT - 25] = [replace(bar, volume=bar.volume * 100) for bar in bars[: AT - 25]]
    heavy = _heavy(bars, at)
    bars[at] = replace(bars[at], volume=heavy - 1)
    longer = bars[:at] if at == AT else bars[at:]
    assert _read(tmp_path, bars) == universe.History(tuple(longer), (), (bars[at].day,))
    bars[at] = replace(bars[at], volume=heavy)
    assert _read(tmp_path, bars) == universe.History(tuple(bars), (bars[at].day,), ())


def test_a_rise_wholly_overnight_is_a_change_of_scale_however_heavy_the_trading(
    tmp_path: Path,
) -> None:
    """A windfall nobody has confirmed is not counted: a disbelieved gain costs no money."""
    bars = _stepped(2, 30)
    bars[30] = replace(bars[30], volume=bars[30].volume * 500)
    assert _read(tmp_path, bars) == universe.History(tuple(bars[30:]), (), (bars[30].day,))


def test_a_move_made_within_the_day_is_the_markets_and_is_read(tmp_path: Path) -> None:
    """Listed on the day it was made and on the next, whose bar sits far from where it began."""
    for by, bars in ((Decimal("0.5"), _stepped(Decimal("0.5"))), (2, _stepped(2))):
        last = _ask(MMM, DAY)[AT - 1].close
        if by != 1:
            bars[AT] = replace(
                bars[AT], open=last, high=max(last, bars[AT].high), low=min(last, bars[AT].low)
            )
        days = (bars[AT].day, bars[AT + 1].day)
        assert _read(tmp_path, bars) == universe.History(tuple(bars), days, ())
        #: the close falls with the low: the market's, so no low is repaired
        assert not any("low repaired" in f for f in _faults(bars))
    spike = list(_ask(MMM, DAY))  #: a bad low long enough ago that the line is not parked for it
    spike[10] = replace(spike[10], low=spike[10].low / 2)
    mended = replace(spike[10], low=min(spike[10].open, spike[10].close))
    assert _read(tmp_path, spike) == universe.History((*spike[:10], mended, *spike[11:]), (), ())
    assert f"{mended.day} low repaired: was {spike[10].low}" in _faults(spike)


def test_a_fall_with_no_volume_to_judge_it_by_is_read_as_the_markets(tmp_path: Path) -> None:
    bars = [replace(bar, volume=0) for bar in _stepped(Decimal("0.5"))]
    assert _read(tmp_path, bars) == universe.History(tuple(bars), (bars[AT].day,), ())
    bars = _stepped(Decimal("0.5"), 30)
    bars[30] = replace(bars[30], volume=0)  #: quoted on the new scale, and nothing traded at it
    assert _read(tmp_path, bars) == universe.History(tuple(bars[30:]), (), (bars[30].day,))


def test_research_reads_the_longest_run_on_one_scale_and_lists_the_moves_inside_it(
    tmp_path: Path,
) -> None:
    bars = _stepped(Decimal("0.5"), 30, tuple(_stepped(Decimal("0.5"), 10)))
    for at in (20, 70):  #: a bad low between the two changes of scale, and one after both
        bars[at] = replace(bars[at], low=bars[at].low / 2)
    cuts = (bars[10].day, bars[30].day)
    kept = tuple(bars[30:])
    mended = replace(bars[70], low=min(bars[70].open, bars[70].close))
    assert _read(tmp_path, bars) == universe.History((*kept[:40], mended, *kept[41:]), (), cuts)
    even = _stepped(Decimal("0.5"), 43)[1:]  #: two runs as long: the later is read
    assert len(even) == 84
    assert _read(tmp_path, even) == universe.History(tuple(even[42:]), (), (even[42].day,))


def test_a_move_the_line_records_as_real_is_no_longer_a_question(tmp_path: Path) -> None:
    bars = _stepped(Decimal("0.5"))
    line = replace(MMM, real_moves=frozenset({(bars[AT].day, bars[AT].close)}))
    assert _read(tmp_path, bars, line) == universe.History(tuple(bars), (), ())


def test_breadth_counts_each_sessions_advances_and_declines_and_skips_a_line_with_no_bar(
    tmp_path: Path,
) -> None:
    kept, path = universe.SP500[:2], tmp_path / database.LIVE
    universe.refresh(path, DAY, kept, _ask)
    held = database.daily(path, MMM)
    counted = universe.breadth(path, [*kept, universe.SP500[2]])
    assert list(counted) == [b.day for b in held[1:]]
    for before, bar in zip(held, held[1:], strict=False):
        assert counted[bar.day] == ((2, 0) if bar.close > before.close else (0, 2))


def test_a_line_the_broker_cannot_name_is_corrected_or_retired_with_its_reason() -> None:
    held = {line.symbol: line for line in universe.FTSE350}
    assert (held["IHG"].venue, held["IHG"].currency) == ("LSE", "GBP"), "London's pound line"
    assert not set(universe.RETIRED) & set(held) and all(universe.RETIRED.values())
    #: America's three the broker names no contract for (29 Nov): retired, never dropped silently
    assert {"BLFS", "CWEN-A", "TCBI"} <= set(universe.RETIRED)
    assert not set(universe.RETIRED) & {line.symbol for line in universe.UNIVERSE}


def test_his_twenty_two_lines_are_one_list_each_the_masters_own_line() -> None:
    """His 12:4x, 29 Nov: the 22 lines he named, one list the greenkeeper keeps whole."""
    his = "3LGO IBIT VUAG IITU 5QQQ AI3 3SMH SOX4 SPCX MUSK NVDA 3NVD MU 2MU AMD 3AMD VHYG"
    assert [ln.symbol for ln in universe.WATCHLIST] == (
        his + " ICDU IUSU ICSU IESU PLTR 3ANT"
    ).split()
    master = {ln.symbol: ln for ln in (*LINES, *STUDIED)}
    assert all(master.get(ln.symbol, ln) is ln for ln in universe.WATCHLIST), "one home of facts"
    us = {ln.symbol for ln in universe.WATCHLIST if ln.venue == "US"}
    assert us == {"IBIT", "SPCX", "NVDA", "MU", "AMD", "PLTR"}
    assert not set(STUDIED) & set(universe.UNIVERSE), "being watched widens no study"


def test_the_universe_holds_the_russell_1000_and_2000_from_a_published_list() -> None:
    """iShares' IWB and IWM holdings of 3 Dec 2026, less what the S&P lists already name."""
    others = set(universe.SP500 + universe.NASDAQ100 + universe.MIDCAP400 + universe.SMALLCAP600)
    russell = universe.RUSSELL
    assert len(russell) == len(set(russell)) == 1480 and not set(russell) & others
    assert universe.LISTS["russell"] == russell and set(russell) <= set(universe.UNIVERSE)
    assert {(ln.venue, ln.currency, ln.leverage, ln.uk_tax) for ln in russell} == {
        ("US", "USD", 1, NO_TAX)
    }
    assert not {ln.symbol for ln in russell} & set(universe.RETIRED)


def _funds(tmp_path: Path, months: int, london: float) -> Path:
    """The ten kinds' funds in a database: each US fund rises and falls by its own steps in
    dollars at one pound to the dollar, each London fund follows by `london` of them."""
    path = tmp_path / database.LIVE
    for kind, (us, uk) in universe.BROAD.items():
        for name, venue, by in ((us, "US", 1.0), (uk, "LSE", london)):
            line = next(ln for ln in universe.UNIVERSE if (ln.symbol, ln.venue) == (name, venue))
            held, price = [], Decimal(100)
            for n in range(months):
                price *= Decimal(1 + by * (0.03 if n % 3 else -0.02) * (1 + len(kind) % 5 / 10))
                held.append(Bar(date(2020 + n // 12, 1 + n % 12, 3), price, price, price, price, 5))
            universe.keep(path, date(2030, 1, 1), [line], lambda *_, h=held: tuple(h))
    return path


def test_each_broad_fund_names_its_london_twin_and_both_are_on_the_list_the_history_is_kept_for(
    tmp_path: Path,
) -> None:
    named = {(ln.symbol, ln.venue): ln for ln in universe.UNIVERSE}
    assert len(universe.BROAD) == 10
    for kind, (us, uk) in universe.BROAD.items():
        assert (us, "US") in named and (uk, "LSE") in named, kind
    #: 14 Dec: listed in dollars, so every answer, in pounds, was refused and its bars stopped
    assert named["XMWX", "LSE"].currency == "GBP"
    pounds = {date(2020 + n // 12, 1 + n % 12, 3): Decimal(1) for n in range(72)}
    path = _funds(tmp_path, 72, 1.0)
    said = universe.stand(path, date(2030, 1, 1), pounds, named)
    assert {s.kind for s in said} == set(universe.BROAD)
    assert all(s.first == (date(2020, 1, 3),) * 2 and s.agree and s.agree > 0.99 for s in said)
    assert all("stands" in s.says() and s.holes[0] > 1000 for s in said)
    gone = {key: ln for key, ln in named.items() if key != ("CBU7", "LSE")}
    with pytest.raises(LookupError, match="medium US Treasuries"):
        universe.stand(path, date(2030, 1, 1), pounds, gone)


def test_a_london_fund_whose_months_do_not_follow_its_proxy_does_not_stand(tmp_path: Path) -> None:
    named = {(ln.symbol, ln.venue): ln for ln in universe.UNIVERSE}
    pounds = {date(2020 + n // 12, 1 + n % 12, 3): Decimal(1) for n in range(72)}
    odd = universe.stand(_funds(tmp_path, 72, -1.0), date(2030, 1, 1), pounds, named)
    assert all("DOES NOT STAND" in s.says() for s in odd)
    short = universe.stand(_funds(tmp_path / "s", 20, 1.0), date(2030, 1, 1), pounds, named)
    assert all(s.agree is None and "too few months" in s.says() for s in short)


def test_a_month_whose_last_day_has_no_rate_is_left_out_and_an_empty_rate_table_is_refused(
    tmp_path: Path,
) -> None:
    named = {(ln.symbol, ln.venue): ln for ln in universe.UNIVERSE}
    pounds = {date(2020 + n // 12, 1 + n % 12, 3): Decimal(1) for n in range(72) if n != 30}
    path, day = _funds(tmp_path, 72, 1.0), date(2030, 1, 1)
    said = universe.stand(path, day, pounds, named)
    assert all(s.agree and s.agree > 0.99 for s in said), "a missing rate made a -100% month"
    with pytest.raises(LookupError, match="no rates"):
        universe.stand(path, day, {}, named)


def test_the_ten_scored_funds_are_kept_with_dividends_beside_their_prices_as_traded(
    tmp_path: Path,
    five_shares: tuple[Line, ...],
) -> None:
    path = tmp_path / database.LIVE
    traded = {line: _ask(line, DAY) for line in universe.FUNDS_SCORED}
    assert len(traded) == 10 and universe.keep(path, DAY, universe.FUNDS_SCORED, _ask) == {}

    def adjusted(by: Decimal, refuse: str = "") -> Callable[..., tuple[Bar, ...]]:
        def ask(line: Line, day: date, since: date) -> tuple[Bar, ...]:
            own = line in universe.REFERENCE_SERIES or line.symbol.endswith("-ADJUSTED")
            assert (own, since) == (True, archive.REFERENCE_SINCE)
            if line.symbol == refuse + "-ADJUSTED":
                raise TimeoutError("the archive did not answer")
            return tuple(_scaled(bar, by) for bar in _ask(line, day))

        return ask

    assert universe.keep_scored_adjusted(tmp_path, DAY, adjusted(Decimal("0.9"))) == ""
    for line, twin in zip(universe.FUNDS_SCORED, universe.FUNDS_ADJUSTED, strict=False):
        assert database.daily(path, line) == traded[line]  # the price as traded, unchanged
        assert database.daily(path, twin) == tuple(_scaled(b, Decimal("0.9")) for b in traded[line])
    said = universe.keep_scored_adjusted(tmp_path, DAY, adjusted(Decimal("0.8"), "GLD"))
    assert (
        said.startswith("; with dividends refused: GLD-ADJUSTED (TimeoutError")
        and "VTI" not in said
    )
    twins = {t.symbol: database.daily(path, t) for t in universe.FUNDS_ADJUSTED}
    assert twins["VTI-ADJUSTED"] == tuple(
        _scaled(b, Decimal("0.8")) for b in traded[universe.FUNDS_SCORED[0]]
    )
    assert twins["GLD-ADJUSTED"][0].close == traded[universe.FUNDS_SCORED[6]][0].close * Decimal(
        "0.9"
    )
    assert sum(len(h) > 0 for h in twins.values()) == len(universe.FUNDS_ADJUSTED)
    assert all(database.daily(path, share) for share in five_shares)
    assert said.count("ADJUSTED") == 1
    night = universe.nightly(tmp_path, DAY, (MMM,), _ask, whole=adjusted(Decimal("0.7"), "TLT"))
    assert "refused: TLT-ADJUSTED" in night and "VTI" not in night


def test_the_funds_cards_read_with_dividends_are_each_asked_for_their_dividend_twin(
    tmp_path: Path,
) -> None:
    """Root-blocker row 640: every fetch refused, each wanted fund's twin is named as asked."""

    def refuse(line: Line, *_: object, **__: object) -> tuple[Bar, ...]:
        raise TimeoutError(f"the archive did not answer for {line.symbol}")

    said = universe.keep_scored_adjusted(tmp_path, date(2026, 11, 13), refuse)
    wanted = "BIL HYG JNK TIP IWM DIA VNQ LQD EWJ VGK BND VWO".split()
    unasked = [s for s in wanted if f"{s}-ADJUSTED" not in said]
    assert not unasked, f"never asked with dividends: {unasked}"


def test_the_sector_funds_and_the_oil_fund_cards_wait_for_are_asked_for_their_dividend_twin(
    tmp_path: Path,
) -> None:
    """Part of RB-857: drafts g81 (the nine sector funds) and g2318 (USO) read prices with
    dividends added back; every fetch refused, each fund's twin is still named as asked."""

    def refuse(line: Line, *_: object, **__: object) -> tuple[Bar, ...]:
        raise TimeoutError(f"the archive did not answer for {line.symbol}")

    said = universe.keep_scored_adjusted(tmp_path, date(2026, 11, 13), refuse)
    wanted = "USO XLB XLE XLF XLI XLK XLP XLU XLV XLY".split()
    unasked = [s for s in wanted if f"{s}-ADJUSTED" not in said]
    assert not unasked, f"never asked with dividends: {unasked}"


def test_every_s_and_p_500_share_is_asked_with_its_dividends_added_back(tmp_path: Path) -> None:
    """Part of RB-857: every fetch refused, each S&P 500 share's dividend twin is named as asked."""

    def refuse(line: Line, *_: object, **__: object) -> tuple[Bar, ...]:
        raise TimeoutError(f"the archive did not answer for {line.symbol}")

    said = universe.keep_scored_adjusted(tmp_path, date(2026, 11, 13), refuse)
    shares = [ln.symbol for ln in universe.SP500 if ln.venue == "US"]
    assert shares
    unasked = [s for s in shares if f"{s}-ADJUSTED" not in said]
    assert not unasked, f"{len(unasked)} of {len(shares)} S&P 500 shares never asked with dividends"


def _disagreements(research: Iterable[Line], master: Iterable[Line]) -> tuple[str, ...]:
    """Each fact (venue, currency, leverage) a ticker held by both lists has differently."""
    held = {line.symbol: line for line in master}
    return tuple(
        f"{line.symbol}: {fact} {getattr(line, fact)} in the research list, "
        f"{getattr(held[line.symbol], fact)} in the master"
        for line in research
        if line.symbol in held
        for fact in ("venue", "currency", "leverage")
        if getattr(line, fact) != getattr(held[line.symbol], fact)
    )


def test_a_ticker_held_by_the_research_list_and_the_master_with_other_facts_is_named_by_its_fact() -> (  # noqa: E501
    None
):
    """TST-10: the research list, the master and the venue facts are one contract."""
    assert _disagreements(universe.UNIVERSE, POLLED_LINES) == ()
    held = POLLED_LINES[0]
    other = "USD" if held.currency == "GBP" else "GBP"
    found = _disagreements((replace(held, currency=other),), POLLED_LINES)
    assert len(found) >= 1
    assert held.symbol in found[0] and "currency" in found[0]
    levered = replace(held, leverage=held.leverage + 2)
    assert any("leverage" in f for f in _disagreements((levered,), POLLED_LINES))


def test_a_research_line_takes_the_masters_facts_and_its_venues_currency_never_its_own_typed_copy() -> (  # noqa: E501
    None
):
    """A ticker the master holds is the master's line whatever is typed; one it does not hold
    takes its venue's currency from the master's table, none typed."""
    held = next(line for line in POLLED_LINES if line.venue == "LSE")
    other = "USD" if held.currency == "GBP" else "GBP"
    assert universe._lines("LSE", f"{held.symbol}:3", currency=other) == (held,)
    (plain,) = universe._lines("US", "ZZZQ")
    assert plain.currency == CURRENCY["US"] and plain.leverage == 1


def test_the_funds_the_waiting_strategy_cards_trade_are_plain_us_research_lines() -> None:
    """Root-blocker rows 659, 660, 663: each fund a waiting card trades is one plain US line."""
    wanted = "DBA DBB DBE DBP FXF FXY FXE UUP FEZ PALL ICF RWX IEV GSG".split()
    held = {ln.symbol: ln for ln in universe.UNIVERSE if ln.venue == "US"}
    missing = [s for s in wanted if s not in held]
    assert not missing, f"not on the research list: {missing}"
    assert all((held[s].leverage, held[s].currency) == (1, "USD") for s in wanted)


WANTED = """TBF SPXU UGA EWA EWD EWH EWK EWL EWM EWN EWO EWP EWQ EWS EWW EZA EPI EIS ECH TUR THD
UWM URE UBT UST DDM UGL AGQ SH PSQ SQQQ BWX RPV""".split()


def test_the_us_funds_the_waiting_cards_name_are_held_once_as_us_lines_in_dollars() -> None:
    """Each fund a waiting card names is one American line in dollars on the research list."""
    held: dict[str, list[tuple[str, str]]] = {}
    for line in universe.UNIVERSE:
        held.setdefault(line.symbol, []).append((line.venue, line.currency))
    missing = [s for s in WANTED if s not in held]
    assert missing == [], f"not on the research list: {' '.join(missing)}"
    assert {s: held[s] for s in WANTED if held[s] != [("US", "USD")]} == {}


def test_the_held_us_funds_researched_strategies_wait_for_are_each_asked_with_dividends_added_back() -> (  # noqa: E501
    None
):
    wanted = "XLB XLE XLF XLI XLK XLP XLU XLV XLY USO ACWI AGG GSG EMB SLV ICF RWX IEV".split()
    read = {ln.symbol: ln for ln in universe.FUNDS_READ}
    absent = [s for s in wanted if s not in read or read[s].venue != "US" or read[s].leverage != 1]
    assert not absent, f"not on the dividend fetch list as plain US funds: {absent}"
    twins = [ln.symbol for ln in universe.FUNDS_ADJUSTED]
    assert {s + TAG for s in wanted} <= set(twins)
    assert len(twins) == len(set(twins))


def test_the_other_held_plain_us_funds_with_ten_years_are_each_asked_with_dividends() -> None:
    """RB-893: the held, unleveraged US funds with ten years of daily bars, each on the list."""
    wanted = """DBA DBB DBE DBP FXF FXY FXE UUP FEZ PALL UGA EWA EWD EWH EWK EWL EWM EWN EWO EWP
EWQ EWS EWW EZA EPI EIS ECH TUR THD BWX RPV""".split()
    read = {ln.symbol: ln for ln in universe.FUNDS_READ}
    absent = [s for s in wanted if s not in read]
    assert not absent, f"not on the dividend fetch list: {' '.join(absent)}"
    plain = {s: (read[s].venue, read[s].leverage, read[s].currency) for s in wanted}
    assert {s: v for s, v in plain.items() if v != ("US", 1, "USD")} == {}
    assert not [ln.symbol for ln in universe.FUNDS_READ if ln.leverage != 1]
    assert not {"SH", "PSQ", "TBF", "SPXU", "SQQQ"} & set(read)
    twins = [ln.symbol for ln in universe.FUNDS_ADJUSTED]
    assert {s + TAG for s in wanted} <= set(twins)
    assert len(twins) == len(set(twins))


def test_the_plain_inverse_funds_are_each_asked_with_dividends_and_no_geared_one_is() -> None:
    """RB-1040: a row's gains hold dividends, so SH, PSQ and TBF are judged only once kept so."""
    twins = {ln.symbol for ln in universe.FUNDS_ADJUSTED}
    assert {s + TAG for s in ("SH", "PSQ", "TBF")} <= twins
    assert not {s + TAG for s in ("SPXU", "SQQQ")} & twins


def test_every_held_plain_us_fund_is_asked_with_dividends_added_back() -> None:
    """RB-857 part 1: every held unleveraged US fund is on the dividend list, once."""
    twinned = {ln.symbol for ln in DESK_REFERENCE}
    read = {ln.symbol for ln in (*universe.FUNDS_SCORED, *universe.FUNDS_READ)}
    plain = [
        ln.symbol
        for ln in universe.ETFS
        if ln.venue == "US" and ln.leverage == 1 and ln.symbol not in twinned
    ]
    absent = [s for s in plain if s not in read]
    assert not absent, f"held plain US funds not asked with dividends: {' '.join(absent)}"
    assert not [ln.symbol for ln in universe.FUNDS_READ if ln.leverage != 1]
    assert not twinned & {ln.symbol for ln in universe.FUNDS_READ}
    twins = [ln.symbol for ln in universe.FUNDS_ADJUSTED]
    assert len(twins) == len(set(twins))


@pytest.mark.usefixtures("five_shares")
def test_the_vix_index_and_eight_currencies_against_the_dollar_are_kept_whole_each_night_and_never_studied(  # noqa: E501
    tmp_path: Path,
) -> None:
    """RB-857 part 5: the free daily series the VIX and currency pages need, kept."""
    asked: dict[str, Line] = {}

    def whole(line: Line, day: date, since: date) -> tuple[Bar, ...]:  # noqa: ARG001
        asked[archive._name(line)] = line  # noqa: SLF001  # the archive's own name for a line
        return tuple(Bar(b.day, b.open, b.high, b.low, b.close, 0) for b in _ask(line, day))

    universe.nightly(tmp_path, DAY, (universe.SP500[0],), _ask, whole=whole)
    wanted = ["^VIX"] + [f"{c}USD=X" for c in "EUR JPY CHF AUD NZD CAD NOK SEK".split()]
    missing = [name for name in wanted if name not in asked]
    assert not missing, f"not asked of the archive each night: {' '.join(missing)}"
    kept = {name: asked[name] for name in wanted}
    facts = {name: (ln.venue, ln.currency, ln.leverage) for name, ln in kept.items()}
    assert {n: f for n, f in facts.items() if f != ("US", "USD", 1)} == {}
    empty = [n for n, ln in kept.items() if not database.daily(tmp_path / database.LIVE, ln)]
    assert not empty, f"asked but not kept: {' '.join(empty)}"
    assert not set(kept.values()) & set(universe.UNIVERSE)


@pytest.mark.usefixtures("five_shares")
def test_the_us_yield_curve_from_three_months_to_thirty_years_is_kept_each_night_and_never_studied(  # noqa: E501
    tmp_path: Path,
) -> None:
    """RB-857: the four free daily Treasury yields, kept as reference series."""
    asked: dict[str, Line] = {}

    def whole(line: Line, day: date, since: date) -> tuple[Bar, ...]:  # noqa: ARG001
        asked[archive._name(line)] = line  # noqa: SLF001  # the archive's own name for a line
        return _ask(line, day)

    universe.nightly(tmp_path, DAY, (universe.SP500[0],), _ask, whole=whole)
    kept = {name: asked.get(name) for name in ["^IRX", "^FVX", "^TNX", "^TYX"]}
    assert all(kept.values()), f"not asked of the archive each night: {kept}"
    assert {(ln.venue, ln.currency, ln.leverage) for ln in kept.values() if ln} == {
        ("US", "USD", 1)
    }
    assert all(database.daily(tmp_path / database.LIVE, ln) for ln in kept.values() if ln)
    assert not set(kept.values()) & set(universe.UNIVERSE)


@pytest.mark.usefixtures("five_shares")
def test_brent_the_dollar_index_bond_volatility_and_the_nine_day_vix_are_kept_each_night_and_never_studied(  # noqa: E501
    tmp_path: Path,
) -> None:
    """Twelve researched strategies wait on daily reference series the archive gives free."""
    asked: list[str] = []

    def ask(line: Line, day: date) -> tuple[Bar, ...]:
        asked.append(line.symbol)
        return _ask(line, day)

    universe.nightly(tmp_path, DAY, (universe.SP500[0],), ask)
    wanted = ["BZ=F", "DX-Y.NYB", "^MOVE", "^VIX9D"]
    assert [s for s in wanted if s not in asked] == [], "a reference series not asked"
    assert not set(wanted) & {ln.symbol for ln in universe.UNIVERSE}  # never a line to study


def test_every_held_nasdaq_100_and_midcap_400_share_is_fetched_with_dividends_added_back() -> None:
    """RB-857 part 1, then every held share: the next two lists after the S&P 500."""
    shares = {
        ln.symbol: ln for ln in (*universe.NASDAQ100, *universe.MIDCAP400) if ln.venue == "US"
    }
    twins = {ln.symbol: ln for ln in universe.SHARES_ADJUSTED}
    absent = sorted(s for s in shares if s + TAG not in twins)
    assert not absent, f"held shares not fetched with dividends: {len(absent)}, {absent[:10]}"
    facts = {s: (ln.venue, ln.currency, ln.leverage) for s, ln in shares.items()}
    kept = {
        s: (twins[s + TAG].venue, twins[s + TAG].currency, twins[s + TAG].leverage) for s in shares
    }
    assert {s: f for s, f in kept.items() if f != facts[s]} == {}
    assert all(twins[s + TAG].adjusted for s in shares)
    names = [ln.symbol for ln in (*universe.FUNDS_ADJUSTED, *universe.SHARES_ADJUSTED)]
    assert len(names) == len(set(names))


def test_the_lines_strategies_wait_for_are_kept_fresh_and_enter_no_judged_list() -> None:
    """On the research list, which the night refreshes and the greenkeeper fills, as the master's
    own lines; in none of the lists the board judges on, trades, or keeps with dividends."""
    assert set(AWAITED) <= set(universe.UNIVERSE)
    waited = {(ln.venue, ln.symbol) for ln in AWAITED}
    judged = (universe.WATCHLIST, universe.FUNDS_SCORED, universe.BROADS, judge_board.funds())
    for others in (*judged, judge_traded.london()):
        assert waited.isdisjoint((ln.venue, ln.symbol) for ln in others)
    assert {f"{ln.symbol}{TAG}" for ln in AWAITED}.isdisjoint(
        ln.symbol for ln in universe.FUNDS_ADJUSTED
    )


def test_brent_the_dollar_index_and_nine_day_vix_are_kept_nightly_as_reference() -> None:
    kept = [ln.symbol for ln in universe.REFERENCE_SERIES]
    assert {"BZ=F", "DX-Y.NYB", "^VIX9D", "^DJI", "^TNX", "^GSPC"} <= set(kept)
    assert len(kept) == len(set(kept))
    assert not set(kept) & {ln.symbol for ln in universe.UNIVERSE}, "no study reads one as a line"
