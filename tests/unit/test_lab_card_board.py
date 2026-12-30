"""Known answers for a card's row on the board: judged on its own fund at full weight over that
fund's own years, traded at the price its card names, and refused by name when its card is not
confirmed or its prices are not held."""

import runpy
import sys
from collections.abc import Sequence
from dataclasses import replace
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from desk import venues
from desk.lines import POUND, TAG, Line
from desk.store import Bar
from lab import (
    block_weights,
    card_board,
    card_freeze,
    card_rows,
    history_bars,
    judge_board,
    judge_board_crash,
    judge_book,
    judge_catalogue_tries,
    judge_results,
    judge_rung_command,
    judge_strategies,
    judge_ticket,
    judge_told,
    judge_top,
    judge_traded,
    judge_trial,
)
from lab.judge_book import FULL
from lab.judge_holdings import Holdings

FIRST, LAST = date(2001, 1, 2), date(2003, 12, 31)
SHY_FROM = date(2002, 7, 30)
RAN = date(2026, 12, 22)
ROW = """card = "reversal/made-up.md"
card_sha256 = "abc"
lines = ["{fund}"]
when = "every_close"
fill = "{fill}"
prices = "as_traded"
entry = "close_lowest_of"
exit = "close_highest_of"
stop = "no_stop"
filter = "no_filter"
params = {{ entry = {{ n = 3 }}, exit = {{ n = 3 }} }}
{more}
[[cases]]
closes = [10, 9, 8, 9, 10, 11]
wants = [0, 0, 1, 0, 0, 0]
"""


class Store:
    """A made-up store: each fund a wave of its own, its dividend twin half its price, opens a
    penny in the pound over the close before; SHY from its own first day; the short rate 5%."""

    def __init__(self) -> None:
        self.held: dict[str, list[Bar]] = {}
        days = venues.sessions("US", FIRST, LAST)
        for at, fund in enumerate(("SPY", "GLD", "SHY")):
            mine = [d for d in days if d >= (SHY_FROM if fund == "SHY" else FIRST)]
            wave = 100 + 10 * np.sin(np.arange(len(mine)) / (4 + at)) * (fund != "SHY")
            for tail, share in (("", 1.0), (TAG, 0.5)):
                closes = [Decimal(str(round(float(p) * share, 2))) for p in wave]
                opens = [closes[0], *(round(c * Decimal("1.01"), 2) for c in closes[:-1])]
                self.held[fund + tail] = [
                    Bar(d, o, max(o, c), min(o, c), c, 1000)
                    for d, o, c in zip(mine, opens, closes, strict=True)
                ]
        five = Decimal(5)
        months = [date(y, m, 1) for y in (2000, 2001, 2002, 2003) for m in range(1, 13)]
        self.held["USBILL"] = [Bar(d, five, five, five, five, 0) for d in months]

    def __call__(self, line: Line) -> Sequence[Bar]:
        if line.symbol not in self.held:
            raise ValueError(f"{line.symbol} is not held")
        return self.held[line.symbol]

    traded = __call__


@pytest.fixture
def store() -> Store:
    """The made-up store."""
    return Store()


@pytest.fixture
def cards(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Three made-up cards' rows, confirmed and frozen."""
    for module in (card_rows, card_freeze):
        monkeypatch.setattr(module, "CARDS", tmp_path)
    monkeypatch.setattr(card_freeze, "FROZEN_ROWS", tmp_path / "frozen" / "rows.txt")
    (tmp_path / "frozen").mkdir()
    _write(tmp_path, "g1", fund="SPY", fill="same_close")
    _write(tmp_path, "g2", fund="SPY", fill="next_open")
    _write(tmp_path, "g3", fund="GLD", fill="next_close")
    return tmp_path


def _write(folder: Path, name: str, fund: str, fill: str, more: str = "") -> None:
    """One row, and the frozen file made again with every row in it."""
    (folder / f"{name}.toml").write_text(ROW.format(fund=fund, fill=fill, more=more), "utf-8")
    ids = sorted(path.stem for path in folder.glob("*.toml"))
    marks = "\n".join(f'{i} = "{card_freeze.mark(i)}"' for i in ids)
    known = "\n".join(f'{i} = "abc"' for i in ids)
    card_freeze.FROZEN_ROWS.write_text(f"[rows]\n{marks}\n[confirmed]\n{known}\n", "utf-8")


def _held(name: str, store: Store) -> tuple[card_board.Fed, Holdings]:
    """The row as the board registers it."""
    fed = card_board.read(name, store)
    fed.register(name)
    return fed, Holdings(name, fed.closes, fed.days)


def test_one_fund_is_judged_alone_at_full_weight_over_its_own_years(
    cards: Path, store: Store
) -> None:
    """Never a ninth each of nine funds, nor from the day the youngest of them began: SPY alone is
    two columns, itself and cash, from its own first day though SHY began later."""
    fed, held = _held("g1", store)
    assert cards and fed.closes.shape == (len(fed.days), 2) and fed.days[0] == FIRST
    assert set(np.unique(fed.decided[:, 0])) == {0, FULL} and not fed.decided[:, 1].any()
    assert fed.closes[0, 0] == 5000  #: its gains are its dividend twin's
    gold, _ = _held("g3", store)
    assert gold.closes.shape[1] == 3 and not gold.decided[:, [0, 2]].any()
    assert gold.decided[:, 1].any() and held.name == "g1"


def test_a_row_on_a_list_of_days_starts_where_its_list_does_never_silent_before_it(
    cards: Path, store: Store
) -> None:
    """Prices held from 2001 and full moons from January 2003: the row is read from the list's first
    session, and no earlier day is told as one out of the market."""
    window = 'window = { anchor = "new_moon_days", from = -1, to = 1 }'
    (cards / "g9.toml").write_text(
        'card = "calendar/made-up.md"\ncard_sha256 = "abc"\nlines = ["GLD"]\n'
        f'when = {{ {window} }}\nfill = "same_close"\nprices = "as_traded"\n'
        '[[cases]]\nfrom = "2003-04-14"\nto = "2003-04-15"\ntrades = []\n',
        "utf-8",
    )
    fed = card_board.read("g9", store)
    assert fed.days[0] == date(2003, 1, 21) and fed.decided[:, 1].any()


def test_each_fill_is_the_one_the_card_names(cards: Path, store: Store) -> None:
    """The same rule: bought at the close it decided on, at the next open, or at the next close,
    each at that price to the penny; the first days alone say the same."""
    fed, same = _held("g1", store)
    day = int(np.flatnonzero(fed.decided[:, 0])[0])
    free = judge_book.Costs(0, 0, 0)
    book = same.book(1_000_000, free)
    assert cards and same.how is None and book.held[day][0] == 1_000_000 // fed.closes[day, 0]
    fed, opened = _held("g2", store)
    book = opened.book(1_000_000, free)
    assert opened.how is not None and opened.how.fills is not None
    price = int(opened.how.fills[day + 1, 0])
    assert price == round(store.held["SPY" + TAG][day + 1].open * 100) != fed.closes[day + 1, 0]
    assert not book.held[day][0] and book.held[day + 1][0] == 1_000_000 // price
    short = Holdings("g2", fed.closes[: day + 2], fed.days[: day + 2])
    assert short.book(1_000_000, free).held == book.held[: day + 2]
    fed, late = _held("g3", store)
    day = int(np.flatnonzero(fed.decided[:, 1])[0])
    held = late.book(1_000_000, free).held
    assert not held[day][1] and held[day + 1][1] == 1_000_000 // fed.closes[day + 1, 1]


def test_a_card_that_puts_the_same_sum_in_each_trade_is_never_compounded(
    cards: Path, store: Store
) -> None:
    """Its book is told so, whatever its fill, and its words say it."""
    _write(cards, "g4", "SPY", "same_close", more='sum = "fixed"')
    fed, held = _held("g4", store)
    assert fed.how is not None and fed.how.fixed and fed.how.fills is None
    assert fed.said.endswith("; the same sum each trade")
    assert held.how is not None and held.how.fixed


def test_cash_before_its_fund_began_earns_the_months_short_rate(cards: Path, store: Store) -> None:
    """5% a year up to SHY's first close, to the rounding of a penny; never nothing."""
    fed, _ = _held("g1", store)
    began = fed.days.index(SHY_FROM)
    years = (SHY_FROM - FIRST).days / 365
    grown = fed.closes[began, 1] / fed.closes[0, 1]
    assert cards and grown == pytest.approx(np.exp(0.05 * years), abs=5e-4)
    del store.held["USBILL"]
    with pytest.raises(card_board.Waits, match="WAITS DATA, cash before 2002-07-30"):
        card_board.read("g1", store)


def test_an_open_not_adjusted_as_its_close_is_never_a_fill(cards: Path, store: Store) -> None:
    """The dividend twin's opens left at the traded price would buy at twice the close's scale."""
    raw, twin = store.held["SPY"], store.held["SPY" + TAG]
    store.held["SPY" + TAG] = [
        Bar(b.day, r.open, max(b.high, r.open), b.low, b.close, 1)
        for b, r in zip(twin, raw, strict=True)
    ]
    with pytest.raises(card_board.Waits, match="SPY's open on 2001-01-02 is not adjusted"):
        card_board.read("g2", store)
    assert cards and card_board.read("g1", store).same_close  #: it fills at no open


def test_a_younger_fund_is_waited_for_its_own_sessions_never_the_older_ones(
    cards: Path, store: Store
) -> None:
    """Nothing is held until the youngest fund read can be decided on, so a crash inside that wait
    is untested: sessions the older fund alone had are no warm-up of the younger's."""
    _write(cards, "g4", fund='SPY", "GLD', fill="same_close")
    row = card_rows.one("g4", cards)
    assert card_board.read("g4", store).warm == row.warm + 1
    for name in ("GLD", "GLD" + TAG):
        store.held[name] = store.held[name][400:]
    young = card_board.read("g4", store)
    assert young.days[0] == store.held["GLD"][0].day and young.warm == row.warm + 1


def test_a_row_that_trades_a_leveraged_fund_waits_for_its_plain_index(
    cards: Path, store: Store
) -> None:
    """Beside itself a doubled fund's rise reads as skill: it is not judged until the market rung is
    given the index it doubles."""
    for tail in ("", TAG):
        store.held["SSO" + tail] = store.held["SPY" + tail]
    _write(cards, "g4", fund="SSO", fill="same_close")
    with pytest.raises(card_board.Waits, match="SSO is leveraged"):
        card_board.read("g4", store)


@pytest.mark.parametrize("cut", [slice(None, 300), slice(300, None), slice(300, 301)])
def test_an_open_with_no_traded_one_to_hold_it_against_is_never_a_fill(
    cards: Path, store: Store, cut: slice
) -> None:
    """A card whose signal reads dividend prices never reads the traded ones, so a traded series
    that starts late, ends early or has a hole would let opens in unchecked."""
    _write(cards, "g4", fund="SPY", fill="next_open")
    text = (cards / "g4.toml").read_text("utf-8").replace("as_traded", "with_dividends")
    (cards / "g4.toml").write_text(text, "utf-8")
    assert card_board.read("g4", store).how is not None
    first = store.held["SPY"][cut][0].day
    del store.held["SPY"][cut]
    with pytest.raises(card_board.Waits, match=f"SPY's open on {first} has no traded one"):
        card_board.read("g4", store)


@pytest.mark.parametrize("fund", ["SPY", "SHY"])
def test_a_false_open_of_the_market_or_of_cash_waits_though_the_row_trades_another(
    cards: Path, store: Store, fund: str
) -> None:
    """Both stand in the grid of fills beside the fund the row trades."""
    _write(cards, "g4", fund="GLD", fill="next_open")
    assert card_board.read("g4", store).how is not None
    bars = store.held[fund + TAG]
    bad = bars[200]
    top = bad.close * Decimal("1.2")
    bars[200] = Bar(bad.day, top, top, bad.low, bad.close, 1000)
    with pytest.raises(card_board.Waits, match=f"{fund}'s open on {bad.day} is not adjusted"):
        card_board.read("g4", store)


def test_cash_whose_short_rate_stops_early_or_a_year_not_yet_begun_waits(
    cards: Path, store: Store
) -> None:
    """A rate's month never stands for the months after it, nor an empty span for a year."""
    rates = store.held["USBILL"]
    for lost in (range(3, 8), range(3, 4)):  #: from March 2002 on, and March alone
        gone = [date(2002, month, 1) for month in lost]
        store.held["USBILL"] = [bar for bar in rates if bar.day not in gone]
        with pytest.raises(card_board.Waits, match="the short rate is not held"):
            card_board.read("g1", store)
    store.held["USBILL"] = rates
    _write(cards, "g4", fund="SPY", fill="same_close", more='judged_from = "2004-01-02"')
    with pytest.raises(card_board.Waits, match="no session is held from 2004-01-02 on"):
        card_board.read("g4", store)


def test_the_gate_names_what_a_row_still_lacks(cards: Path) -> None:
    """No row at all, a card no second reader confirmed, a row changed since it was frozen."""
    assert card_board.gate("g1") is None
    assert "it has no faithful card's row" in str(card_board.gate("g99"))
    with (cards / "g1.toml").open("a", encoding="utf-8") as row:
        row.write("# changed\n")
    assert str(card_board.gate("g1")).startswith("NOT FROZEN")
    card_freeze.FROZEN_ROWS.write_text("[rows]\n[confirmed]\n", "utf-8")
    assert str(card_board.gate("g1")).startswith("NOT CONFIRMED")


def test_a_day_out_of_the_market_reads_nothing_over_cash_whatever_cash_paid(
    cards: Path, store: Store
) -> None:
    """The one treatment of idle money, the ladder's own: paid the cash fund's gain, or the short
    rate before the fund began, which then comes off the whole account; a held day is not."""
    for name in ("g1", "g2"):
        fed, held = _held(name, store)
        book, _ = held.own_book()
        shares = np.array(book.held)[:, 0]
        out = np.flatnonzero((shares[1:] == 0) & (shares[:-1] == 0)) + 1
        began = fed.days.index(SHY_FROM)
        assert cards and out.min() < began < out.max()
        assert np.abs(book.returns[out]).max() < 1e-12
        assert np.abs(np.delete(book.returns, out)).max() > 1e-3


def test_a_row_whose_prices_are_not_held_waits_with_what_is_missing(
    cards: Path, store: Store
) -> None:
    """No series with dividends, a missing session, years before the first bar, too few sessions
    before the years asked, no open, and a row that does not say what its signals read."""

    def missing(name: str) -> str:
        with pytest.raises(card_board.Waits) as why:
            card_board.read(name, store)
        assert str(why.value).startswith("WAITS DATA, ")
        return str(why.value)

    _write(cards, "g4", "SPY", "same_close", more='judged_from = "1999-01-04"')
    assert "from 2001-01-02, not 1999-01-04" in missing("g4")
    _write(cards, "g4", "SPY", "same_close", more='judged_from = "2001-01-03"')
    assert "SPY holds 1 sessions before 2001-01-03, 3 are read" in missing("g4")
    _write(cards, "g4", "SPY", "same_close", more='judged_from = "2002-01-02"')
    assert card_board.read("g4", store).days[0] == date(2002, 1, 2)
    path = cards / "g4.toml"
    path.write_text(path.read_text("utf-8").replace('prices = "as_traded"\n', ""), "utf-8")
    assert "which prices" in missing("g4")
    twin = store.held["SPY" + TAG]
    zero = twin[9]
    twin[9] = Bar(zero.day, Decimal(0), zero.high, zero.low, zero.close, 1)
    assert f"no open inside its day on {zero.day}" in missing("g2")
    lost = twin.pop(9).day
    assert f"first {lost}" in missing("g1")
    del store.held["GLD" + TAG]
    assert "GLD with its dividends in is not held" in missing("g3")


def test_every_row_and_every_setting_of_it_ever_run_is_a_try_and_an_exact_copy_is_one(
    cards: Path,
) -> None:
    """A set of cards raises the luck mark for each of its cards, not for itself alone."""
    before = len(judge_catalogue_tries.tried())
    _write(cards, "g4", "SPY", "same_close", more='copies = ["connors_double_7"]')
    assert len(judge_catalogue_tries.tried()) == before
    _write(cards, "g4", "SPY", "same_close", more='copies = "near: another list"')
    assert len(judge_catalogue_tries.tried()) == before + 1
    _write(cards, "g4", "SPY", "same_close", more='tried = ["n = 5", "n = 9"]')
    assert len(judge_catalogue_tries.tried()) == before + 3
    _write(cards, "g4", "SPY", "same_close", more="tried = 6")
    assert len(judge_catalogue_tries.tried()) == before + 7


def test_no_ticket_ranking_or_london_figure_takes_a_card_for_one_of_the_old_rules(
    cards: Path, store: Store, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Each says it trades its own funds, or has no answer kept, and reads no price for it."""
    got = judge_traded.read("g1", store, {})
    assert isinstance(got, judge_traded.NotJudged) and "its own funds" in got.why
    with pytest.raises(ValueError, match="g1: no paper ticket, its newest answer"):
        judge_ticket.make("g1", store, cards, Decimal(1))
    sound = {"g1": {"rungs": {}, "verdict": "passed"}}
    monkeypatch.setattr(judge_trial, "sound", lambda _: sound)
    monkeypatch.setattr(judge_results, "newest", lambda _: sound)
    monkeypatch.setattr(judge_top, "why_out", lambda _: "")
    monkeypatch.setattr(judge_top, "ranked", lambda names, *_: (LAST, "up", dict.fromkeys(names)))
    row = judge_top.rank(cards, store, datetime(2026, 1, 1))
    assert "its own funds" in row["out"]["g1"] and not row["figures"]


def test_the_board_judges_a_row_on_its_own_grid_and_says_what_was_judged(
    cards: Path, store: Store, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Through the command: the row's own two columns, at a mark that counts every rule tried, its
    funds, years, fill and prices in its own words; one that waits is one line; an unwritten name
    is still refused."""
    seen: list[tuple[object, ...]] = []

    def rows(*given: object, **more: object) -> tuple[str, ...]:
        seen.append((*given, more["said"]))
        return ("a row",)

    monkeypatch.setattr(judge_board, "_rows", rows)
    _write(cards, "g2", "SPY", "next_open", more='variant = "our form"')
    assert judge_board.command(store, RAN, only="g2") == ("a row",)
    (names, closes, days, judged, tries, said) = seen[0]
    assert names == ("g2",) and judged == RAN and isinstance(tries, tuple) and len(tries) > 193
    assert isinstance(days, tuple) and (days[0], days[-1]) == (FIRST, LAST)
    assert np.array_equal(np.asarray(closes), judge_strategies.REGISTERED["g2"].closes)
    assert said == (
        f"; our form; on SPY from {FIRST} to {LAST}, decided on prices as traded, traded at the"
        " next open, gains with dividends"
    )
    with (cards / "g2.toml").open("a", encoding="utf-8") as row:
        row.write("# changed since it was frozen\n")
    (shut,) = judge_board.command(store, RAN, only="g2")
    assert shut.startswith("g2: NOT FROZEN") and len(seen) == 1
    del store.held["GLD"]
    (one,) = judge_board.command(store, RAN, only="g3")
    assert one.startswith("g3: WAITS DATA, GLD as traded is not held")
    with pytest.raises(judge_board.Refused, match="no such strategy"):
        judge_board.command(store, RAN, only="g99")


def test_a_cards_volumes_stand_in_the_order_of_its_own_grid_and_unfreeze_no_card(
    cards: Path, store: Store
) -> None:
    """The capacity told of a card reads each fund's shares under that fund's own column, a day a
    row, nothing where a fund had no bar yet."""
    for at, fund in enumerate(("SPY", "GLD", "SHY"), start=1):
        store.held[fund + TAG] = [replace(b, volume=at) for b in store.held[fund + TAG]]
    fed = card_board.read("g3", store)
    got = judge_told.card_volumes("g3", store, fed.days)
    assert cards and got.shape == fed.closes.shape and got[-1].tolist() == [1, 2, 3]
    assert (got[:, 2] == 0).sum() == sum(day < SHY_FROM for day in fed.days) > 0


def test_every_rung_answers_a_strategy_of_one_fund_and_cash(cards: Path, store: Store) -> None:
    """No rung takes ten columns for granted, whatever the fill."""
    for name in ("g1", "g2"):
        fed, _ = _held(name, store)
        got = judge_board.asked_whole(name, fed.closes, fed.days)
        assert cards and set(got.said) == {rung.name for rung in judge_board.BOARD_RUNGS}


def test_the_last_year_is_opened_for_the_one_name_judged_and_for_no_other(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Any name is judged with its last year shut. Asked to open it, the command goes to the one
    function that writes it down first, for the very name it then judges: opened for one and
    judging another would spend the first one's only look on the second."""
    how: list[dict[str, object]] = []
    monkeypatch.setattr(history_bars, "reader", lambda _home, **given: how.append(given))
    for asked, name in (([], None), (["g1"], "g1")):
        assert judge_board._asked_for(asked) == (name, False)
        judge_board._door(tmp_path, name, opened=False)
    assert how == [{"sealed": True}] * 2
    opened: list[str] = []
    monkeypatch.setattr(judge_trial, "open_last_year", lambda _data, name, *_: opened.append(name))
    only, look = judge_board._asked_for(["--open-last-year", "g1"])
    judge_board._door(tmp_path, only, look)
    assert only == "g1" and opened == ["g1"]
    for wrong in (
        ["--open-last-year", "g1", "g2"],
        ["--open-last-year"],
        ["g1", "g2"],
        ["g1", "--open-last-year"],
        ["--open-last-year", "--open-last-year"],
    ):
        with pytest.raises(judge_board.Refused, match="one name at a time"):
            judge_board._asked_for(wrong)
    assert opened == ["g1"]


def test_a_year_not_earned_stays_sealed_and_says_so(tmp_path: Path) -> None:
    """The board says the refusal of the one way past the seal, and nothing is written."""
    with pytest.raises(judge_board.Refused, match="the last year stays sealed: g1"):
        judge_board._door(tmp_path, "g1", opened=True)
    assert not list(tmp_path.rglob("*.json"))


def test_a_cards_last_year_is_looked_for_on_its_own_funds_before_its_one_look_is_spent(
    cards: Path, store: Store, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Its own fund short of that year, or a row that may not be judged, is said first."""
    said = judge_board._lacking("g3", store)
    assert said is not None and said.startswith("its funds have no bar on 20")
    monkeypatch.setattr(judge_board, "unseen", lambda _: [])
    assert judge_board._lacking("g3", store) is None
    del store.held["GLD"]
    assert "GLD as traded is not held" in str(judge_board._lacking("g3", store))
    card_freeze.FROZEN_ROWS.write_text("[rows]\n[confirmed]\n", "utf-8")
    assert cards and "NOT CONFIRMED" in str(judge_board._lacking("g3", store))


def test_the_command_told_two_names_opens_no_last_year_at_all(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The command itself, run as typed: it stops before either name's one look is spent."""
    opened: list[str] = []
    monkeypatch.setattr(judge_trial, "open_last_year", lambda _data, name, *_: opened.append(name))
    monkeypatch.setenv("KESTREL2_DATA", str(tmp_path))
    monkeypatch.setattr(sys, "argv", ["judge_board", "--open-last-year", "g1", "g2"])
    monkeypatch.delitem(sys.modules, "lab.judge_board")
    with pytest.raises(SystemExit) as ended:
        runpy.run_module("lab.judge_board", run_name="__main__")
    assert not opened, f"the last year was opened for {opened}"
    assert "one name at a time" in str(ended.value)


HELD = """entry = "every_close"
exit = "no_exit"
filter = "no_filter"
params = {}
[[cases]]
closes = [10, 9, 8]
wants = [1, 1, 1]
"""
SOLD = """entry = "every_close"
exit = "close_below_average"
filter = "close_above_average"
params = { exit = { n = 20 }, filter = { n = 20 } }
[[cases]]
before = { bars = 20, close = 10 }
closes = [11, 12, 8]
wants = [1, 1, 0]
"""


def _through_2008(fell: float) -> Store:
    """The made-up store, its one fund from 2003 to 2021: rising a little but for the 2008 crash,
    when it loses `fell` of its price between October 2007 and March 2009."""
    store = Store()
    days = venues.sessions("US", date(2003, 1, 2), date(2021, 12, 30))
    crash = [date(2007, 10, 9) <= d <= date(2009, 3, 9) for d in days]
    price = 100 * np.exp(np.cumsum(np.where(crash, np.log(1 - fell) / sum(crash), 0.0002)))
    for fund, line in (("SPY", price), ("SHY", np.full(len(days), 80.0))):
        cents = [Decimal(str(round(float(p), 2))) for p in line]
        store.held[fund] = [Bar(d, c, c, c, c, 1) for d, c in zip(days, cents, strict=True)]
        store.held[fund + TAG] = store.held[fund]
    return store


@pytest.mark.parametrize(("rule", "stands"), [(HELD, False), (SOLD, True)])
def test_a_card_judged_from_2013_still_answers_for_what_it_lost_in_2008(
    cards: Path, rule: str, stands: bool
) -> None:
    """Its gains count from the year its card asks, its falls whenever it took them: the one that
    held all through 2008 lost 30% and is refused by crash, the one that had sold is not. Every
    other rung is handed the judged days alone."""
    _write(cards, "g5", "SPY", "same_close", more='judged_from = "2013-01-02"')
    head = (cards / "g5.toml").read_text("utf-8")
    judged = 'judged_from = "2013-01-02"\nstop = "no_stop"\n'
    (cards / "g5.toml").write_text(head[: head.index("entry = ")] + judged + rule, "utf-8")
    fed, h = _held("g5", _through_2008(0.3))
    assert fed.days[0] == date(2013, 1, 2) and h.whole.days[0] == date(2003, 1, 2)
    assert fed.said.endswith("crash and stress read from 2003-01-02")
    assert "untested" not in judge_board_crash.said(h.whole.days, h.whole.warm)
    crash = next(rung for rung in judge_board.BOARD_RUNGS if rung.name == "crash")
    assert judge_board._asked("g5", crash, fed.closes, fed.days) is stands
    assert len(h.own_book()[0].returns) == len(h.closes) == len(fed.days)


def test_a_card_asked_over_all_its_years_is_its_own_whole_history(
    cards: Path, store: Store
) -> None:
    """Nothing is kept beside it, and a crash before its fund began is untested, never survived."""
    _, h = _held("g1", store)
    assert cards and h.whole is h and "the 2008 crash" in judge_board_crash.said(h.days, h.warm)


def _named(folder: Path, name: str, more: str, fund: str = "GLD", fill: str = "next_open") -> None:
    """A row bought and sold on a second series' closes, `more` its other words."""
    _write(folder, name, fund, fill, more=more)


def _add_series(store: Store, name: str) -> list[bool]:
    """A reference series as the archive keeps one, with no dividend twin, and one bar on a day the
    exchange was shut: whether the made-up row wants to be in after each session's close."""
    days = venues.sessions("US", FIRST, LAST)
    closes = [20 + 5 * float(np.sin(n / 9)) for n in range(len(days))]
    line = {d: Decimal(str(round(c, 4))) for d, c in zip(days, closes, strict=True)}
    shut = {date(2001, 12, 25): Decimal(1)}
    store.held[name] = [Bar(d, c, c, c, c, 0) for d, c in sorted((line | shut).items())]
    told, inside = list[bool](), False
    prices = list(line.values())
    for n, now in enumerate(prices):
        last = prices[max(0, n - 2) : n + 1]
        if len(last) == 3:
            inside = now < max(last) if inside else now == min(last)
        told.append(inside)
    return told


def test_a_row_is_decided_by_a_second_named_series_and_holds_its_fund_on_its_days_alone(
    cards: Path, store: Store
) -> None:
    """RB-1024: the VIX decides, gold is held, on the days the VIX says and no other; what the VIX
    does afterwards changes no day already decided."""
    told = _add_series(store, "^VIX")
    _named(cards, "g6", 'signal = "^VIX"')
    fed = card_board.read("g6", store)
    assert fed.closes.shape == (len(fed.days), 3) and fed.days[0] == FIRST
    assert (fed.decided[:, 1] == FULL).tolist() == told and 50 < sum(told) < len(told) - 50
    assert not fed.decided[:, [0, 2]].any() and "on GLD from" in fed.said
    assert "decided on ^VIX" in fed.said
    late = store.held["^VIX"]
    late[400:] = [replace(bar, close=Decimal(900) - n) for n, bar in enumerate(late[400:])]
    again = card_board.read("g6", store)
    same = fed.days.index(late[399].day) + 1
    assert np.array_equal(again.decided[:same], fed.decided[:same])
    assert not np.array_equal(again.decided, fed.decided)


def test_a_reference_series_is_never_held_nor_read_before_it_is_known_nor_guessed(
    cards: Path, store: Store
) -> None:
    """It may decide and never be bought; the VIX closes after the exchange, so no trade at that
    same close reads it; one not held, or lacking a session, is refused by its name."""
    _add_series(store, "^VIX")

    def why(name: str) -> str:
        with pytest.raises(card_board.Waits) as said:
            card_board.read(name, store)
        return str(said.value)

    _named(cards, "g6", 'signal = "GLD"', fund="^VIX")
    assert "^VIX is a reference series, read and never held" in why("g6")
    _named(cards, "g6", 'signal = "^VIX"', fill="same_close")
    assert "^VIX is not known at that close" in why("g6")
    _named(cards, "g6", 'signal = "^VVIX"')
    assert "^VVIX as published is not held" in why("g6")
    _named(cards, "g6", 'signal = "^NOTHING"')
    assert "^NOTHING is no fund of the desk's list" in why("g6")
    _named(cards, "g6", 'signal = "^VIX"')
    text = (cards / "g6.toml").read_text("utf-8")
    (cards / "g6.toml").write_text(text.replace('"no_stop"', '"percent_stop"'), "utf-8")
    with pytest.raises(ValueError, match="g6: stop: the signal's prices are not those paid"):
        card_board.read("g6", store)
    (cards / "g6.toml").write_text(text, "utf-8")
    lost = store.held["^VIX"].pop(300).day
    assert f"^VIX: 1 days lacking or no session, first {lost}" in why("g6")


def test_a_row_that_gains_from_a_fall_holds_a_plain_inverse_fund_on_its_short_days_alone(
    cards: Path, store: Store
) -> None:
    """RB-1040: SPY decides and SH, minus one times its index, is held on those days, at its own
    prices, the daily reset's drag in them; it must be told as our variant, never the author's, and
    a geared inverse fund still waits."""
    told = _add_series(store, "SPY")
    bars = [bar for bar in store.held["SPY"] if bar.day != date(2001, 12, 25)]
    store.held["SPY"] = store.held["SPY" + TAG] = bars
    for fund in ("SH", "SPXU"):
        for tail in ("", TAG):
            store.held[fund + tail] = store.held["GLD" + tail]
    ours = 'signal = "SPY"\nvariant = "an inverse fund in place of the short sale"'
    _named(cards, "g6", ours, fund="SH")
    fed = card_board.read("g6", store)
    assert (fed.decided[:, 1] == FULL).tolist() == told and not fed.decided[:, [0, 2]].any()
    assert fed.closes[:, 1].tolist() == [round(b.close * 100) for b in store.held["SH" + TAG]]
    assert "SH gains as its index falls, one for one each day" in fed.said
    for unsaid in ('signal = "SPY"', 'signal = "SPY"\nvariant = "our next-open form"'):
        _named(cards, "g6", unsaid, fund="SH")
        with pytest.raises(card_board.Waits, match="NOT CONFIRMED, SH is an inverse fund"):
            card_board.read("g6", store)
    _named(cards, "g6", ours, fund="SPXU")
    with pytest.raises(card_board.Waits, match="SPXU is leveraged"):
        card_board.read("g6", store)


def test_a_row_on_weekly_bars_decides_as_each_week_closes_and_holds_until_the_next(
    cards: Path, store: Store
) -> None:
    """RB-1025: the made-up rule on SPY's weekly closes, worked out here by hand: a week is
    read on its Friday, one a holiday cut short at the next session, never on a day inside it."""
    _named(cards, "g6", 'bars = "weekly"', fund="SPY", fill="same_close")
    fed = card_board.read("g6", store)
    closes = {bar.day: bar.close for bar in store.held["SPY"]}
    days, wanted, weeks, inside = list(closes), list[bool](), list[Decimal](), False
    for n, day in enumerate(days):
        new = n and day.isocalendar()[:2] != days[n - 1].isocalendar()[:2]
        ended = [days[n - 1]] if new and days[n - 1].weekday() != 4 else []
        for last in [*ended, *([day] if day.weekday() == 4 else [])]:
            weeks.append(closes[last])
            if len(three := weeks[-3:]) == 3:
                inside = weeks[-1] < max(three) if inside else weeks[-1] == min(three)
        wanted.append(inside)
    assert (fed.decided[:, 0] == FULL).tolist() == wanted and 50 < sum(wanted) < len(wanted) - 50
    _named(cards, "g7", "", fund="SPY", fill="same_close")
    daily = card_board.read("g7", store)
    assert fed.warm > 5 * (daily.warm - 1) and not np.array_equal(daily.decided, fed.decided)
    with pytest.raises(ValueError, match="bars 'monthly' is not 'weekly'"):
        _named(cards, "g6", 'bars = "monthly"', fund="SPY")
        card_board.read("g6", store)


CALM = """card = "allocation/made-up.md"
card_sha256 = "abc"
lines = ["SPY", "GLD"]
when = "month_end"
fill = "same_close"
prices = "as_traded"
weigh = { calm = 2, by = "BY" }
EACH
[[cases]]
first = "2019-01"
closes.SPY = [100, 110, 99]
closes.GLD = [100, 105, 99.75]
wants = [{}, {}, { SPY = 0.3333, GLD = 0.6667 }]
"""


@pytest.mark.parametrize("by", ["months", "days"])
def test_a_row_weighed_by_calm_holds_each_fund_by_one_over_its_swing(
    cards: Path, store: Store, by: str
) -> None:
    """RB-1025: SPY swings twice as far as gold in the case, so it has half gold's weight. On the
    board the weights are the calm block's, of closes up to each month end and none after."""
    (cards / "g6.toml").write_text(CALM.replace("BY", by).replace("EACH", ""), "utf-8")
    fed = card_board.read("g6", store)
    held = {f: [bar.close for bar in store.held[f]] for f in ("SPY", "GLD")}
    ends = [n for n in range(len(fed.days) - 1) if fed.days[n].month != fed.days[n + 1].month]
    assert not fed.decided[: ends[0 if by == "days" else 2]].any()
    for n, at in enumerate(ends[2:], 2):
        seen = [ends[n - 2], ends[n - 1], at] if by == "months" else [at - 2, at - 1, at]
        told = block_weights.weights({f: [held[f][k] for k in seen] for f in held}, 2)
        wanted = [float(told["SPY"]) * FULL, float(told["GLD"]) * FULL, 0]
        assert fed.decided[at] == pytest.approx(wanted, abs=1)
        assert np.array_equal(fed.decided[at], fed.decided[at + 5])
    assert fed.decided.sum(axis=1).max() <= FULL


def test_a_calm_weight_under_its_average_is_left_in_cash_and_a_wrong_weighing_is_refused(
    cards: Path,
) -> None:
    """Each fund judged alone: SPY, under its own mean, leaves its three quarters idle and gold
    keeps its own quarter, never more. The weights replace a fixed share, never beside one."""
    each = 'each = { over_average = 2, equal = "keep" }'
    text = CALM.replace("BY", "months").replace("EACH", each)
    text = text.replace("99.75]", "99.75, 109.725]").replace("110, 99]", "110, 99, 89.1]")
    text = text.replace("{ SPY = 0.3333, GLD = 0.6667 }", "{}, { GLD = GOLD }")
    path = cards / "g6.toml"
    #: SPY's last two moves are both -10%: no swing, so no weight can be told
    path.write_text(text.replace("GOLD", "0.25"), "utf-8")
    with pytest.raises(ValueError, match="SPY: no swing"):
        card_rows.one("g6", cards)
    path.write_text(text.replace("89.1", "94.05").replace("GOLD", "0.25"), "utf-8")
    assert card_rows.one("g6", cards).calm is not None
    for old, new in (
        ('"months"', '"weeks"'),
        ("calm = 2", "calm = 1"),
        ("over_average = 2", "over_average = 2, share = 0.5"),
        ('"month_end"', '{ window = { anchor = "month_end", from = -1, to = 1 } }'),
    ):
        path.write_text(path.read_text("utf-8").replace(old, new, 1), "utf-8")
        with pytest.raises(ValueError, match="g6: "):
            card_rows.one("g6", cards)
        path.write_text(path.read_text("utf-8").replace(new, old, 1), "utf-8")


def test_a_jump_in_a_fund_a_card_only_reads_is_refused_as_one_in_the_fund_it_holds_is(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """28 Dec: g2344 holds gold on what gold and Treasuries did over a year. An unrecorded 2 for 1
    split planted in the Treasuries it only reads changed its gold days and refused nothing, while
    the same split in gold was refused. Each is refused by name now; whole prices are not."""
    days = venues.sessions("US", date(2005, 1, 3), date(2008, 12, 31))
    split = days[600]

    def bars(line: Line, jumped: str) -> Sequence[Bar]:
        if line.symbol == "USBILL":
            return [
                Bar(date(y, m, 1), *(Decimal(5),) * 4, 0)
                for y in range(2005, 2009)
                for m in range(1, 13)
            ]
        fund = line.symbol.removesuffix(TAG)
        rise = {"GLD": 0.02, "IEF": 0.01, "SPY": 0.01, "SHY": 0.001}[fund]
        out = []
        for n, day in enumerate(days):
            price = 100 + rise * n + (fund != "SHY") * (n % 5) * 0.1
            half = 0.5 if fund == jumped and day >= split else 1.0
            out.append(Bar(day, *(Decimal(str(round(price * half, 2))),) * 4, 1000))
        return out

    monkeypatch.setattr(card_board, "gate", lambda _: None)
    held: dict[str, int] = {}
    got: dict[str, tuple[str, ...]] = {}

    def take(names: tuple[str, ...], closes: Any, days: Any, *_: Any, **__: Any) -> tuple[str, ...]:
        h = Holdings(names[0], closes, days)
        left = judge_rung_command.refused(h)
        held[jumped] = int((h.held()[:, 1] > 0).sum())
        assert judge_rung_command.holdings(h, {"refused": 0.0}) is (not left)
        return tuple(x.line for x in left)

    for jumped in ("", "IEF", "GLD"):

        def door(line: Line, fund: str = jumped) -> Sequence[Bar]:
            return bars(line, fund)

        door.traded = door  # type: ignore[attr-defined]
        got[jumped] = judge_board._card("g2344", door, RAN, (), None, take)
    assert held["IEF"] < held[""], "the split it only reads changed what it held"
    assert got == {"": (), "IEF": ("IEF" + TAG,), "GLD": ("GLD" + TAG,)}


DEARER = date(2003, 6, 2)  #: from here a planted pound buys 1.25 dollars, before it 1.60


def _london(store: Store) -> None:
    """One London fund planted beside the made-up New York funds, on London's own sessions."""
    days = venues.sessions("LSE", FIRST, LAST)
    closes = [Decimal(str(round(100 + 8 * np.sin(n / 5), 2))) for n in range(len(days))]
    opens = [closes[0], *closes[:-1]]
    store.held["VUSA"] = [
        Bar(d, o, max(o, c), min(o, c), c, 1000)
        for d, o, c in zip(days, opens, closes, strict=True)
    ]
    store.held["VUSA" + TAG] = store.held["VUSA"]
    new_york = venues.sessions("US", FIRST - timedelta(5), LAST)
    each = [Decimal("1.6") if d < DEARER else Decimal("1.25") for d in new_york]
    store.held[POUND.symbol] = [Bar(d, r, r, r, r, 0) for d, r in zip(new_york, each, strict=True)]


def test_a_row_of_london_funds_is_answered_on_london_sessions(cards: Path, store: Store) -> None:
    """A row of one London fund is judged on London's sessions, its own closes as held; the market
    and the cash beside it show their last New York close from an earlier day; a row naming both
    markets waits and says so."""
    _write(cards, "l1", fund="VUSA", fill="same_close")
    _london(store)
    fed = card_board.read("l1", store)
    assert fed.days[0] == date(2001, 1, 3)
    assert fed.days == venues.sessions("LSE", fed.days[0], fed.days[-1])
    for k, day in enumerate(fed.days):
        own = [b for b in store.held["VUSA"] if b.day == day][0]
        assert fed.closes[k, 1] == round(own.close * 100)
        earlier = [b for b in store.held["SPY" + TAG] if b.day < day][-1]
        rate = [b for b in store.held[POUND.symbol] if b.day < day][-1].close
        assert abs(fed.closes[k, 0] - float(earlier.close * 100 / rate)) <= 1
    with pytest.raises(card_board.Waits, match="two markets"):
        _write(cards, "mixed", fund='SPY", "VUSA', fill="same_close")
        card_board.read("mixed", store)


@pytest.mark.parametrize("fund", ["SPY", "SHY"])
@pytest.mark.parametrize(
    ("lost", "said"), [(slice(-40, -39), "lacking"), (slice(-9, None), "ends")]
)
def test_a_london_row_waits_for_a_new_york_series_with_a_hole(
    cards: Path, store: Store, fund: str, lost: slice, said: str
) -> None:
    """A New York close missing inside the years, or a series that ends early, is refused by name,
    never filled with the close before it."""
    _write(cards, "l1", fund="VUSA", fill="same_close")
    _london(store)
    card_board.read("l1", store)
    del store.held[fund + TAG][lost]
    with pytest.raises(card_board.Waits, match=f"{fund}.*{said}"):
        card_board.read("l1", store)


def test_a_london_fund_whose_rule_reads_new_york_alone_is_answered(
    cards: Path, store: Store
) -> None:
    """A London fund bought on a New York fund's closes is judged on London's sessions, and that
    fund's own hole is refused too."""
    _write(cards, "l2", fund="VUSA", fill="same_close", more='signal = "GLD"')
    _london(store)
    fed = card_board.read("l2", store)
    assert fed.days == venues.sessions("LSE", fed.days[0], LAST)
    assert set(np.unique(fed.decided[:, 1])) == {0, FULL}
    del store.held["GLD"][-40]
    with pytest.raises(card_board.Waits, match="GLD"):
        card_board.read("l2", store)


def test_a_move_of_the_pound_moves_new_yorks_columns_and_never_the_london_funds(
    cards: Path, store: Store
) -> None:
    """The day after the dollar rises by 28 in the 100 the cash fund, still in dollars, is worth as
    much more in pounds and the London fund shows its own close; with no rate the row waits."""
    _write(cards, "l3", fund="VUSA", fill="same_close")
    _london(store)
    fed = card_board.read("l3", store)
    at = next(k for k, day in enumerate(fed.days) if day > DEARER)
    assert fed.closes[at, 2] / fed.closes[at - 1, 2] == pytest.approx(1.28, abs=0.002)
    own = {b.day: b.close for b in store.held["VUSA"]}
    assert [fed.closes[k, 1] for k in (at - 1, at)] == [
        round(own[fed.days[k]] * 100) for k in (at - 1, at)
    ]
    assert "in pounds" in fed.said
    del store.held[POUND.symbol][300:320]
    with pytest.raises(card_board.Waits, match="pound's price in dollars is not held before"):
        card_board.read("l3", store)
    del store.held[POUND.symbol]
    with pytest.raises(card_board.Waits, match="pound's price in dollars is not held"):
        card_board.read("l3", store)
