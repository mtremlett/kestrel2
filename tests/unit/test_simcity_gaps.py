"""simcity_gaps: a world's days open away from the close before by the line's own gaps, the
same seed the same gaps, and a gap through a resting stop sells at the open below it."""

from __future__ import annotations

import random
from dataclasses import replace
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from test_simcity import BRIEF, LATE, MARKET, NOW, RATES, ROOM, busy

from desk import book, day, halt, orders, simcity, simcity_checks, simcity_night
from desk.broker import Fill
from desk.lines import Line
from desk.orders import Settings
from desk.simcity import THROUGH, _through, history
from desk.simcity_checks import HALTS, RECORDED, SELLS_AT_OPEN, _trading
from desk.store import Bar


def test_a_worlds_opens_differ_from_the_prior_closes_by_the_lines_own_gaps_and_by_its_seed() -> (
    None
):
    def gapped(bar: Bar, at: int) -> Bar:  #: opens 1% over the close before it, every other day
        return replace(bar, open=bar.open * Decimal("1.01"), high=bar.high * 2) if at % 2 else bar

    saved = {x: [gapped(b, at) for at, b in enumerate(bars)] for x, bars in MARKET.items()}
    one, same, other = (simcity._market(saved, random.Random(s)) for s in (1, 1, 2))  # noqa: S311
    assert one == same != other, "the same seed did not give the same gaps"
    for line, made in one.items():
        ratios = {b.open / a.close for a, b in zip(made, made[1:], strict=False)}
        assert len(ratios) > 1, "no gap overnight in the world"
        assert max(ratios) < Decimal("1.02") > min(ratios) > Decimal("0.99"), "not the line's own"
        assert history(saved[line]), "no history"
        assert all(b.low <= min(b.open, b.close) <= b.high for b in made)


def test_a_gap_through_a_resting_stop_sells_at_the_open_below_it_and_is_counted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(simcity, "EVENTS", ((THROUGH, _through),))
    night = busy(monkeypatch, tmp_path, (0, 1))
    assert THROUGH in {s for ran in night.census.values() for s in ran}, "no scenario counted"
    assert not [b for b in night.broken if "gap through a stop" in b or "never happened" in b]


def test_a_gap_through_a_stop_in_the_deep_markets_world_10_sells_at_the_open_below_it() -> None:
    """The deep worlds' gap day was a bank holiday of the stop's line: no bar to open under."""
    (open_line, bars), (shut_line, _) = list(MARKET.items())[:2]
    market = {open_line: bars, shut_line: ()}  #: the second line has no bar on any day: a holiday
    stops = {open_line.symbol: (1, Decimal(9)), shut_line.symbol: (2, Decimal(8))}
    day = bars[0].day
    assert _trading(stops, market, day) == {open_line.symbol: (1, Decimal(9))}
    assert not _trading(stops, market, date.min), "a day no line trades has no stop to jump"


def test_a_gap_past_the_stop_is_judged_at_collect_against_the_loss_limit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(simcity, "EVENTS", ((THROUGH, _through),))
    monkeypatch.setattr(simcity_checks, "BELOW", Decimal("0.2"))  #: a gap far past any limit
    judged = "a gap past the loss limit halts buying as the stop's sale is collected"
    assert not [b for b in busy(monkeypatch, tmp_path / "a", (0, 1)).broken if judged in b]
    for judge in (book, day):  #: nothing, collect or the day's stand-down, judges the gap
        monkeypatch.setattr(judge, "gapped", lambda *_: False)
    night = busy(monkeypatch, tmp_path / "b", (0, 1))
    assert [b for b in night.broken if judged in b], "an unjudged gap was not caught"


def test_a_gap_to_the_low_keeps_every_held_stops_loss_inside_the_limit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        simcity, "EVENTS", (("every line opens at its low", simcity_night._gapped),)
    )
    night = busy(monkeypatch, tmp_path, (0, 1, 2))
    assert night.census, "the gap day never ran"
    assert not [b for b in night.broken if "gap" in b or "never happened" in b], night.broken


def test_a_gap_is_judged_against_the_price_the_shares_were_bought_at_not_the_close_before() -> None:
    line, room = Line("P", "LSE", "GBP", 1), orders.Settings(Decimal(10_000))
    judged = simcity_night._past_the_limit  #: (line, bought at, shares, the gap's low, rate, room)
    # held from 100 and risen to 200: a low of 190 is a gain of 90 a share, never a loss
    assert not judged(line, Decimal(100), 50, Decimal(190), Decimal(1), room)
    # a low of 60 against 100 bought: the stop at 90 is jumped, 40 a share lost over the 5% limit
    assert judged(line, Decimal(100), 50, Decimal(60), Decimal(1), room)
    # a low above the stop never sells it: only the stop's own 10% is lost, inside the limit
    assert not judged(line, Decimal(100), 50, Decimal(95), Decimal(1), room)


def test_the_first_days_interest_is_judged_at_the_desks_own_capital(tmp_path: Path) -> None:
    """BIC-03's promise read a capital of 10,000 while the desk lives on its own (234,000 since
    paper-capital-234k): a first day spending over 10,000 earned nothing and the promise broke
    in nearly every world (worlds 2 and 10, 5 Dec). Judged at the room's capital, it holds."""
    line, on = next(iter(MARKET)), next(iter(MARKET.values()))[0].day
    book.record_rates(tmp_path, on, {line.currency: Decimal(1)})
    buy = Fill("b.1", f"{on}-rule-{line.symbol}", line.symbol, 2_000, Decimal(10), on)
    book._record(tmp_path, [buy])
    life: Any = SimpleNamespace(desk=tmp_path, market=MARKET, room=Settings(Decimal(234_000)))
    trips: Any = [SimpleNamespace(buy=buy)]
    assert simcity_checks._earns(life, trips)
    poorer: Any = SimpleNamespace(desk=tmp_path, market=MARKET, room=Settings(Decimal(10_000)))
    assert not simcity_checks._earns(poorer, trips), "a first day with no idle cash earned"


def test_the_gap_promise_reads_the_halt_by_its_order_and_kind_never_its_words(
    tmp_path: Path,
) -> None:
    at = datetime(2026, 1, 5, 9, tzinfo=UTC)
    halt.call(
        tmp_path, at, "o1-stop: reworded, the desk says it another way", halt.GAP_CALLER, his=False
    )
    halt.call(tmp_path, at, "o2-stop: a halt for another cause", "the watch", his=False)
    assert halt.gaps_on(tmp_path, "o1-stop"), "a reworded gap halt was not found by its order"
    assert not halt.gaps_on(tmp_path, "o2-stop"), "another caller's halt was read as a gap"
    assert not halt.gaps_on(tmp_path, "o3-stop"), "a halt on the wrong order kept the promise"
    assert halt.gap_why("o1-stop", 5).startswith("o1-stop:")


_MORNING, _RESTING = simcity.morning, simcity_checks._trading  #: the desk's own, never a patch


def _owed(patch: pytest.MonkeyPatch, root: Path, night: int, days: list[int]) -> list[str]:
    """The gap promise's findings of one busy world whose stops rest only from that night of
    it on, the gap the only thing done to it; each desk day it lives is counted into days."""
    real_morning, real, nights = _MORNING, _RESTING, [0]

    def counted(*asked: Any) -> Any:
        days[0] += 1
        return real_morning(*asked)

    def rests(stops: Any, market: Any, on: date) -> Any:
        nights[0] += 1
        return real(stops, market, on) if nights[0] >= night else {}

    patch.setattr(simcity, "morning", counted)
    patch.setattr(simcity, "EVENTS", ((THROUGH, _through),))
    patch.setattr(simcity_checks, "_trading", rests)
    return [b for b in busy(patch, root, (0,)).broken if "the gap is owed, never lived" in b]


def test_a_world_that_ends_with_its_gap_still_owed_names_it_and_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert _owed(monkeypatch, tmp_path, 10**6, [0]), "owed passed"


def test_a_gap_still_owed_at_a_worlds_end_is_named_and_one_lived_is_not_within_two_dozen_days(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """His 22 Dec, tests in seconds: the owed gap is red and the lived one clean, both lives
    together living no more than 24 desk days (each day about a quarter of a second)."""
    days = [0]
    assert _owed(monkeypatch, tmp_path / "a", 10**6, days), "owed passed"
    assert not _owed(monkeypatch, tmp_path / "b", 2, days), "a gap lived was named owed"
    assert days[0] <= 24, f"the two lives lived {days[0]} desk days for one gap promise"


def test_each_planted_break_turns_only_its_own_promise_red_on_a_world_of_five_lived_days(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Part of RB-891, his 22 Dec tests in seconds: each gap promise and the weekend's break of the
    book are planted wrong alone on the five-day world, and only that one turns red; the world
    with nothing planted turns none red, and all five lives together are 25 days or fewer."""
    monkeypatch.setattr(simcity, "EVENTS", ((THROUGH, _through),))
    monkeypatch.setattr(simcity_checks, "BELOW", Decimal("0.2"))
    planted = (SELLS_AT_OPEN, RECORDED, HALTS, simcity.NO_FAULT)
    plain = busy(monkeypatch, tmp_path / "plain", (0,), LATE)
    assert not [b for b in plain.broken if any(p in b for p in planted)], "a kept world was red"
    lived = plain.days
    for at, plant in enumerate(planted):
        night = simcity.run(tmp_path / str(at), LATE, ROOM, RATES, NOW, (0,), planted=plant)
        lived += night.days
        red = {p for p in planted if any(p in b for b in night.broken)}
        assert red == {plant}, f"{plant!r} planted wrong turned {red or 'nothing'} red"
    assert lived <= 25, f"the planted breaks lived {lived} days, over 25"


def test_each_gap_promise_turns_red_under_its_own_planted_break(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """His 22 Dec, tests in seconds: each gap promise is planted wrong alone and only that one
    turns red, on a world small enough that the four lives together are 120 days or fewer."""
    monkeypatch.setattr(simcity, "EVENTS", ((THROUGH, _through),))
    monkeypatch.setattr(simcity_checks, "BELOW", Decimal("0.2"))
    gap = (SELLS_AT_OPEN, RECORDED, HALTS)
    plain = busy(monkeypatch, tmp_path / "plain", (0,), BRIEF)
    assert not [b for b in plain.broken if any(p in b for p in gap)], "a kept world was red"
    lived = plain.days
    for at, plant in enumerate(gap):
        night = simcity.run(tmp_path / str(at), BRIEF, ROOM, RATES, NOW, (0,), planted=plant)
        lived += night.days
        red = {p for p in gap if any(p in b for b in night.broken)}
        assert red == {plant}, f"{plant!r} planted wrong turned {red or 'nothing'} red"
    assert lived <= 120, f"the planted gap breaks lived {lived} days, over 120"


def test_a_weekend_break_of_the_books_agreement_turns_red_in_two_lives_of_two_dozen_days(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """RB-891: the weekend break planted and not, on a world of twelve sessions, both lives
    together 24 desk days or fewer (100 on main, 26 Dec)."""
    monkeypatch.setattr(simcity, "EVENTS", ((THROUGH, _through),))
    promise = simcity.NO_FAULT
    twelfth = sorted({b.day for bars in MARKET.values() for b in bars})[11]
    weeks = {x: [b for b in bars if b.day <= twelfth] for x, bars in MARKET.items()}
    plain = simcity.run(tmp_path / "plain", weeks, ROOM, RATES, NOW, (0,))
    assert not [b for b in plain.broken if promise in b], "a kept world was red"
    night = simcity.run(tmp_path / "broken", weeks, ROOM, RATES, NOW, (0,), planted=promise)
    assert [b for b in night.broken if promise in b], "the planted break turned nothing red"
    assert plain.days + night.days <= 24, f"the two lives lived {plain.days + night.days} days"


def test_a_weekend_break_of_the_books_agreement_turns_its_promise_red(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The ticked box money-weekend-break-book-apart's name, kept until its card names the test
    above: the same case, on the twelve-session world."""
    test_a_weekend_break_of_the_books_agreement_turns_red_in_two_lives_of_two_dozen_days(
        tmp_path, monkeypatch
    )
