"""simcity_incidents: each incident night is green when the desk names it, red without that."""

from __future__ import annotations

import contextlib
import sqlite3
from collections.abc import Callable
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from test_simcity import BRIEF, MARKET, NOW, RATES, SHORT, WIDE

from desk import (
    bars,
    book,
    book_parts,
    command,
    conformance,
    conformance_parts,
    conformance_tape,
    day,
    day_money,
    day_parts,
    gateway,
    halt,
    incidents,
    keeper,
    keeper_live,
    orders,
    paper,
    placing,
    simcity,
    simcity_incidents,
    simcity_night,
    store,
    venues,
    watch,
)
from desk.broker import Fault
from desk.incidents import gateway_silent as gateway_silent_module
from desk.incidents import hole as hole_module
from desk.incidents import one_line_prices as one_line_prices_module
from desk.incidents.beside import LEFT, SOLD, beside
from desk.incidents.cancelled import CANCELLED, NAMED, cancelled
from desk.incidents.deaf import DEAF, deaf
from desk.incidents.dropped import DROPPED, dropped
from desk.incidents.gateway_silent import STOP_SILENT, gateway_silent
from desk.incidents.halted import HALTED, halted
from desk.incidents.hole import HOLE, PROMISE, hole
from desk.incidents.locked import LOCKED, locked
from desk.incidents.minutes import LIVE, minutes
from desk.incidents.one_line_orders import FAULT_NIGHTS, FAULTED, fault_of, one_line_orders
from desk.incidents.one_line_prices import NO_BAR, NO_PRICE, NO_RATE, ONE_LINE, one_line_prices
from desk.incidents.one_line_stops import STOPS_FAULTED, one_line_stops
from desk.incidents.one_line_store import STORE_FAULTED, one_line_store
from desk.incidents.outside import OUTSIDE, outside
from desk.incidents.parked import PARKED, parked
from desk.incidents.silent import SILENT, silent
from desk.incidents.slow import SLOW, slow
from desk.incidents.stale import REFUSED, STALE, stale
from desk.incidents.unbarred import UNBARRED, unbarred
from desk.incidents.unheld import UNHELD, unheld
from desk.incidents.unreachable import SHUT
from desk.keeper_rotate import Kept
from desk.lines import YARDSTICK
from desk.orders import Refused
from desk.simcity_census import Census
from desk.spans import Five
from desk.store import Bar


def night(patch: pytest.MonkeyPatch, root: Path) -> simcity.Night:
    patch.setattr(simcity, "EVENTS", ((HOLE, hole),))
    patch.setattr(simcity, "EVENTFUL", 1)
    return simcity.run(root, SHORT, WIDE, RATES, NOW, (1, 2, 3))


def test_a_held_line_with_no_bar_refuses_the_day_by_name_and_the_census_counts_it(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    result = night(monkeypatch, tmp_path)
    assert not any(PROMISE in broken for broken in result.broken)
    assert HOLE in result.census["day.run"]


def test_without_the_refusal_the_scenario_is_red(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(day_money, "close", lambda a, line, _upto: a[line][-1].close)
    assert any(PROMISE in broken for broken in night(monkeypatch, tmp_path).broken)


def test_a_holed_line_sold_before_the_close_keeps_the_promise_and_without_the_sale_is_red(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(day_money, "close", lambda a, line, _upto: a[line][-1].close)
    assert any(PROMISE in broken for broken in night(monkeypatch, tmp_path / "held").broken)
    sold = SimpleNamespace(positions=lambda _desk: {})  #: the held line left the book that day
    monkeypatch.setattr(hole_module, "book", sold)
    assert not any(PROMISE in broken for broken in night(monkeypatch, tmp_path / "sold").broken)


def test_shares_beside_the_book_under_a_stop_are_left_under_it_and_the_census_counts_it(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(simcity, "EVENTS", ((LEFT, beside),))
    monkeypatch.setattr(simcity, "EVENTFUL", 1)
    result = simcity.run(tmp_path, SHORT, WIDE, RATES, NOW, (1, 2, 3))
    assert not any(SOLD in broken for broken in result.broken)
    assert LEFT in result.census["day.run"]


def test_selling_the_stopped_shares_on_top_of_the_stop_is_red(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    old = lambda root, broker: tuple(  # noqa: E731 - the stranger list before a stop covered
        (d.name, int(d.broker) - d.book)
        for d in book.differences(book.positions(root), broker.holdings())
        if d.broker > d.book
    )
    monkeypatch.setattr(book, "strangers", old)
    monkeypatch.setattr(simcity, "EVENTS", ((LEFT, beside),))
    monkeypatch.setattr(simcity, "EVENTFUL", 1)
    result = simcity.run(tmp_path, SHORT, WIDE, RATES, NOW, (1, 2, 3))
    assert any(SOLD in broken for broken in result.broken)


def cancelled_night(
    patch: pytest.MonkeyPatch, root: Path, worlds: tuple[int, ...] = (1, 2, 3)
) -> simcity.Night:
    patch.setattr(simcity, "EVENTS", ((CANCELLED, cancelled),))
    patch.setattr(simcity, "EVENTFUL", 1)
    return simcity.run(root, SHORT, WIDE, RATES, NOW, worlds)


def test_an_order_cancelled_unfilled_is_named_and_the_book_stays_the_brokers(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """World 5: a stranded buy cancelled by recovery, sent again and refused by the gate (a
    correlated line) is named that morning under the gate, not the broker."""
    result = cancelled_night(monkeypatch, tmp_path, (1, 2, 3, 5, 9, 16))
    assert not any(NAMED in broken for broken in result.broken)
    assert CANCELLED in result.census["day.run"]


def test_without_naming_the_cancelled_orders_the_scenario_is_red(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(day, "_answer", lambda _root, _day, sent: sent)  #: no list is written
    assert any(NAMED in broken for broken in cancelled_night(monkeypatch, tmp_path).broken)


@pytest.mark.parametrize(
    ("words", "scenario"),
    [
        (HALTED, halted),
        (DROPPED, dropped),
        (OUTSIDE, outside),
        (PARKED, parked),
        (STALE, stale),
        (UNHELD, unheld),
        (UNBARRED, unbarred),
        (LOCKED, locked),
        (LIVE, minutes),
        (SILENT, silent),
        (SLOW, slow),
        (STOP_SILENT, gateway_silent),
    ],
)
def test_a_halt_a_line_outside_an_isa_and_a_parked_yardstick_are_lived_and_kept(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, words: str, scenario: Any
) -> None:
    monkeypatch.setattr(simcity, "EVENTS", ((words, scenario),))
    monkeypatch.setattr(simcity, "EVENTFUL", 1)
    result = simcity.run(tmp_path, SHORT, WIDE, RATES, NOW, (1, 2, 3))
    assert not any(words in broken for broken in result.broken)
    assert words in result.census["day.run"]


def test_without_refusing_a_gapped_yardstick_the_scenario_is_red(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(day_money, "close", lambda a, line, _upto: a[line][-1].close)
    monkeypatch.setattr(simcity, "EVENTS", ((PARKED, parked),))
    monkeypatch.setattr(simcity, "EVENTFUL", 1)
    result = simcity.run(tmp_path, SHORT, WIDE, RATES, NOW, (1, 2, 3))
    assert any(PARKED in broken for broken in result.broken)


def test_a_store_a_session_short_is_refused_and_without_the_refusal_is_red(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(simcity, "EVENTS", ((STALE, stale),))
    monkeypatch.setattr(simcity, "EVENTFUL", 1)
    assert not any(
        REFUSED in b for b in simcity.run(tmp_path, SHORT, WIDE, RATES, NOW, (1,)).broken
    )
    monkeypatch.setattr(keeper, "_short", lambda *_a: False)
    monkeypatch.setattr(bars, "daily", lambda _hot, _line: ())
    red = simcity.run(tmp_path / "red", SHORT, WIDE, RATES, NOW, (1,))
    assert any(REFUSED in b for b in red.broken)


def test_a_market_unheard_is_told_once_in_each_hour_and_without_the_telling_is_red(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(simcity, "EVENTS", ((DEAF, deaf),))
    monkeypatch.setattr(simcity, "EVENTFUL", 1)
    kept = simcity.run(tmp_path / "a", SHORT, WIDE, RATES, NOW, (1, 2, 3))
    assert not any(DEAF in broken for broken in kept.broken) and DEAF in kept.census["day.run"]
    monkeypatch.setattr(watch.Look, "blind", property(lambda _self: None))
    assert any(
        DEAF in b for b in simcity.run(tmp_path / "b", SHORT, WIDE, RATES, NOW, (1, 2, 3)).broken
    )


def test_lines_whose_minute_just_ended_are_not_stale_and_with_a_zero_grace_all_are(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(simcity, "EVENTS", ((LIVE, minutes),))
    monkeypatch.setattr(simcity, "EVENTFUL", 1)
    kept = simcity.run(tmp_path / "a", SHORT, WIDE, RATES, NOW, (1, 2, 3))
    assert not any(LIVE in broken for broken in kept.broken) and LIVE in kept.census["day.run"]
    monkeypatch.setattr(keeper_live, "LATE", timedelta(seconds=-1))
    red = simcity.run(tmp_path / "b", SHORT, WIDE, RATES, NOW, (1, 2, 3))
    assert any(LIVE in b for b in red.broken)


def test_unheld_minute_bars_are_named_stale_and_without_starting_the_lines_it_is_red(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(simcity, "EVENTS", ((UNHELD, unheld),))
    monkeypatch.setattr(simcity, "EVENTFUL", 1)
    kept = simcity.run(tmp_path / "a", SHORT, WIDE, RATES, NOW, (1, 2, 3))
    assert not any(UNHELD in broken for broken in kept.broken)
    monkeypatch.setattr(bars.Round, "timed", lambda *_a: 0)  #: no line is started, none kept
    red = simcity.run(tmp_path / "b", SHORT, WIDE, RATES, NOW, (1, 2, 3))
    assert any(UNHELD in broken for broken in red.broken)


def test_a_plan_with_no_bar_of_the_session_before_is_red_when_it_sizes_from_an_older_one(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(simcity, "EVENTS", ((UNBARRED, unbarred),))
    monkeypatch.setattr(simcity, "EVENTFUL", 1)
    monkeypatch.setattr(
        conformance_parts,
        "_last",
        lambda _x, day_, _h: store.Bar(day_, *(Decimal(1),) * 4, 1),
    )
    red = simcity.run(tmp_path, SHORT, WIDE, RATES, NOW, (1, 2, 3))
    assert any(UNBARRED in broken for broken in red.broken)


def test_without_the_refusal_by_name_a_locked_store_scenario_is_red(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(simcity, "EVENTS", ((LOCKED, locked),))
    monkeypatch.setattr(simcity, "EVENTFUL", 1)
    monkeypatch.setattr(bars, "NoRound", type("Quiet", (Exception,), {}))
    red = simcity.run(tmp_path, SHORT, WIDE, RATES, NOW, (1, 2, 3))
    assert red.deaths or any(LOCKED in b for b in red.broken)


def test_without_the_kill_switch_a_silent_broker_scenario_is_red(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(simcity, "EVENTS", ((SILENT, silent),))
    monkeypatch.setattr(simcity, "EVENTFUL", 1)
    monkeypatch.setattr(book, "turn", lambda *_a: None)  #: the switch is never written
    red = simcity.run(tmp_path, SHORT, WIDE, RATES, NOW, (1, 2, 3))
    assert any(SILENT in b for b in red.broken)


def test_with_each_order_waiting_too_long_the_slow_broker_scenario_is_red(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(simcity, "EVENTS", ((SLOW, slow),))
    monkeypatch.setattr(simcity, "EVENTFUL", 1)
    monkeypatch.setattr(paper, "FILL_SECONDS", 3600)  #: the 19 November wait, made past the step
    red = simcity.run(tmp_path, SHORT, WIDE, RATES, NOW, (1, 2, 3))
    assert any(SLOW in b for b in red.broken)


def test_without_putting_the_account_back_a_silent_gateway_scenario_is_red(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(simcity, "EVENTS", ((STOP_SILENT, gateway_silent),))
    monkeypatch.setattr(simcity, "EVENTFUL", 1)
    monkeypatch.setattr(conformance_parts, "_leave", lambda _side, _run: "left")
    red = simcity.run(tmp_path, SHORT, WIDE, RATES, NOW, (1, 2, 3))
    assert red.deaths or any(STOP_SILENT in b for b in red.broken)


def test_a_closed_gateway_port_is_refused_by_name_and_without_the_refusal_is_red(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    #: the closed port is lived beside the draw
    monkeypatch.setattr(simcity, "eventful", lambda rng, *_: rng.randrange(10**9) < 0)
    kept = simcity.run(tmp_path / "a", SHORT, WIDE, RATES, NOW, (1,))
    assert not any(SHUT in broken for broken in kept.broken) and SHUT in kept.census["day.run"]
    monkeypatch.setattr(gateway, "known", lambda *_a, **_k: gateway.Known(gateway.State.READY, ""))
    with pytest.raises(ConnectionRefusedError, match="4002"):  #: the run goes on to a dead door
        simcity.run(tmp_path, SHORT, WIDE, RATES, NOW, (1,))


def test_a_world_lives_past_a_withdrawn_day_and_meets_its_later_scenarios(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    gone = sorted({b.day for bs in SHORT.values() for b in bs})[20:40:2]
    archive = {x: [b for b in bs if x != YARDSTICK or b.day not in gone] for x, bs in SHORT.items()}
    monkeypatch.setattr(
        simcity, "EVENTS", ((simcity_incidents.OLD, simcity_incidents.old_records),)
    )
    monkeypatch.setattr(simcity, "EVENTFUL", 1)
    result = simcity.run(tmp_path, archive, WIDE, RATES, NOW, (1, 2, 3))
    assert not [b for b in result.broken if "stops on" in b], result.broken
    assert simcity_incidents.OLD in result.census["day.run"], "the scenario never met"


def test_a_session_the_store_withdrew_is_a_still_day_the_world_lives_past() -> None:
    sessions = venues.sessions(YARDSTICK.venue, date(2019, 5, 20), date(2019, 5, 28))
    bars_ = [Bar(d, *(Decimal(10 + i),) * 4, 5) for i, d in enumerate(sessions)]
    gone = bars_.pop(3)
    world = simcity_night._restored(YARDSTICK, bars_)  # noqa: SLF001 - the world's own mending
    assert [b.day for b in world] == list(sessions)
    assert world[3] == Bar(gone.day, *(bars_[2].close,) * 4, 0)
    assert day_money.close({YARDSTICK: world}, YARDSTICK, sessions[-1]) == bars_[-1].close


@pytest.mark.parametrize(
    "incident",
    [
        unbarred,
        gateway_silent,
        one_line_prices_module._no_bar,
        one_line_prices_module._bad_price,
    ],
)
def test_a_london_incident_drawn_on_a_day_london_keeps_shut_is_owed_and_the_day_lived(
    incident: Callable[[simcity._Life, date], bool | None], tmp_path: Path
) -> None:
    """A world lives every session of any venue (#2187), so a morning may be a US session London
    keeps as a holiday (Boxing Day). An incident that plans a London conformance run is still
    owed on it (False) and the day is lived plainly; it stopped a world (deep run 27 Nov, world 2
    on day 1,703: "LSE does not trade on 2025-12-26: it has no hours")."""
    boxing = date(2024, 12, 26)
    assert venues.sessions("US", boxing, boxing) and not venues.sessions("LSE", boxing, boxing)
    life = simcity._Life(tmp_path, MARKET, WIDE, RATES, 1, Census(simcity.PATH))
    assert incident(life, boxing) is False, "drawn on a day London is shut, and not still owed"
    assert [r.day for r in life.records] == [boxing], "the day not lived"


def test_every_incident_comes_from_its_own_module_and_simcity_names_none() -> None:
    every = (*incidents.DRAWN, incidents.LONE)
    for words, scenario in every:
        assert scenario.__module__ == f"desk.incidents.{scenario.__name__}", words
    named = [e for _, e in every if getattr(simcity, e.__name__, 0) is e]
    assert not named, "simcity names an incident"


def test_records_kept_before_the_fx_columns_are_read_and_without_that_the_scenario_is_red(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """23 November: desk-day died on ValueError 'not the desk's records'; #1967 reads them."""
    event = ((simcity_incidents.OLD, simcity_incidents.old_records),)
    monkeypatch.setattr(simcity, "EVENTS", event)
    monkeypatch.setattr(simcity, "EVENTFUL", 1)
    result = simcity.run(tmp_path / "read", SHORT, WIDE, RATES, NOW, (1, 2, 3))
    assert simcity_incidents.OLD not in str(result.broken)
    assert simcity_incidents.OLD in result.census["day.run"]
    monkeypatch.setattr(day_parts, "BEFORE_FX", ["the read of 16 November is gone"])
    result = simcity.run(tmp_path / "refused", SHORT, WIDE, RATES, NOW, (1, 2, 3))
    assert any(simcity_incidents.OLD in broken for broken in result.broken)


def test_a_line_the_broker_cannot_define_is_untradeable_not_missed_and_without_that_is_red(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """23 November: keeper-live MISSED IDTL (no security definition) beside 2MU (no bar); #2031."""
    monkeypatch.setattr(
        simcity, "EVENTS", ((simcity_incidents.UNDEFINED, simcity_incidents.undefined_line),)
    )
    monkeypatch.setattr(simcity, "EVENTFUL", 1)
    result = simcity.run(tmp_path / "read", SHORT, WIDE, RATES, NOW, (1, 2, 3))
    assert simcity_incidents.UNDEFINED not in str(result.broken)
    assert simcity_incidents.UNDEFINED in result.census["day.run"]
    monkeypatch.setattr(keeper_live, "NONE", "the handling of #2031 is gone:")
    result = simcity.run(tmp_path / "refused", SHORT, WIDE, RATES, NOW, (1, 2, 3))
    assert any(simcity_incidents.UNDEFINED in broken for broken in result.broken)


def test_a_link_lost_as_the_day_reads_the_broker_ends_that_day_by_name_and_goes_on(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """24 November: desk-day died on Disconnected (2110); the scenario is green when the day names
    it with nothing sent and the next day runs, and the census counts it."""
    monkeypatch.setattr(
        simcity, "EVENTS", ((simcity_incidents.LINK_LOST, simcity_incidents.link_lost),)
    )
    monkeypatch.setattr(simcity, "EVENTFUL", 1)
    result = simcity.run(tmp_path, SHORT, WIDE, RATES, NOW, (1, 2, 3))
    assert simcity_incidents.LINK_LOST not in str(result.broken)
    assert simcity_incidents.LINK_LOST in result.census["day.run"]


def test_a_link_lost_read_as_a_broker_that_agrees_is_red(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    for name, none in (("strangers", ()), ("_compare", ({}, (), set(), ()))):
        monkeypatch.setattr(book, name, _masked(getattr(book, name), none))
    monkeypatch.setattr(
        simcity, "EVENTS", ((simcity_incidents.LINK_LOST, simcity_incidents.link_lost),)
    )
    monkeypatch.setattr(simcity, "EVENTFUL", 1)
    result = simcity.run(tmp_path, SHORT, WIDE, RATES, NOW, (1, 2, 3))
    promise = f"{simcity_incidents.LINK_LOST} (in 3 worlds"
    assert any(broken.startswith(promise) for broken in result.broken), result.broken


def test_a_venue_never_refreshed_is_refused_naming_its_line_and_without_that_is_red(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """24 November: desk-day Stale, AAPL: no US bars held, never refreshed; the census counts it."""
    never = simcity_incidents.NEVER
    #: lived on a plain morning
    monkeypatch.setattr(simcity, "eventful", lambda rng, *_: rng.randrange(10**9) < 0)
    kept = simcity.run(tmp_path / "read", SHORT, WIDE, RATES, NOW, (1, 2, 3))
    assert never not in str(kept.broken) and never in kept.census["day.run"]
    fresh = Kept(NOW.date(), NOW, 1, {}, frozenset())
    monkeypatch.setattr(keeper, "_kept", lambda _folder: fresh)
    monkeypatch.setattr(bars, "daily", lambda _hot, _line: ())
    red = simcity.run(tmp_path / "red", SHORT, WIDE, RATES, NOW, (1, 2, 3))
    assert any(never in broken for broken in red.broken)


def _masked(real: Callable[..., Any], none: Any) -> Callable[..., Any]:
    def read(root: Path, broker: Any, *beside: Any) -> Any:
        try:
            return real(root, broker, *beside)
        except ConnectionError:  #: the mask: a read that failed is taken to show nothing amiss
            return none

    return read


def test_a_slow_reason_read_never_ends_the_conformance_round_and_without_that_is_red(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """20 November: conformance-london died on TimeoutError: timed out; #1395 marks it unread."""
    event = ((simcity_incidents.SLOW_REASON, simcity_incidents.slow_reason),)
    monkeypatch.setattr(simcity, "MORNINGS", event)
    monkeypatch.setattr(simcity, "eventful", lambda rng, *_: rng.randrange(10**9) < 0)
    result = simcity.run(tmp_path / "read", SHORT, WIDE, RATES, NOW, (1, 2, 3))
    assert simcity_incidents.SLOW_REASON not in str(result.broken)
    assert simcity_incidents.SLOW_REASON in result.census["day.run"]
    monkeypatch.setattr(conformance, "TimeoutError", KeyError, raising=False)  #: the handling gone
    result = simcity.run(tmp_path / "refused", SHORT, WIDE, RATES, NOW, (1, 2, 3))
    assert any(simcity_incidents.SLOW_REASON in broken for broken in result.broken)


def test_a_shut_market_gives_a_rehearsal_order_seconds_and_without_that_is_red(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """22 November: zoo orders waited 120 s each in the rehearsal; its shut door gives 3 s."""
    event = ((simcity_incidents.SHUT_WAIT, simcity_incidents.shut_wait),)
    monkeypatch.setattr(simcity, "MORNINGS", event)
    monkeypatch.setattr(simcity, "eventful", lambda rng, *_: rng.randrange(10**9) < 0)
    result = simcity.run(tmp_path / "read", SHORT, WIDE, RATES, NOW, (1, 2, 3))
    assert simcity_incidents.SHUT_WAIT not in str(result.broken)
    assert simcity_incidents.SHUT_WAIT in result.census["day.run"]
    monkeypatch.setattr(placing, "SHUT_SECONDS", paper.FILL_SECONDS)  #: the short wait gone
    result = simcity.run(tmp_path / "refused", SHORT, WIDE, RATES, NOW, (1, 2, 3))
    assert any(simcity_incidents.SHUT_WAIT in broken for broken in result.broken)


def test_the_slow_step_promise_holds_on_a_day_new_york_trades_at_midnight_utc(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    slow, said = simcity_incidents, list[tuple[str, bool]]()
    world = SimpleNamespace(promise=lambda w, held: said.append((w, held)), live=lambda _on: None)
    for when in (date(2024, 3, 5), date(2020, 5, 11)):
        slow.slow_step(world, when)  # type: ignore[arg-type]
    assert said == [(slow.SLOW_STEP, True)] * 2  #: New York trades at midnight UTC on the first
    monkeypatch.setattr(simcity, "MORNINGS", ((slow.SLOW_STEP, slow.slow_step),))
    monkeypatch.setattr(simcity, "eventful", lambda rng, *_: rng.randrange(10**9) < 0)
    read = simcity.run(tmp_path / "read", SHORT, WIDE, RATES, NOW, (1, 2, 3))
    assert slow.SLOW_STEP not in str(read.broken) and slow.SLOW_STEP in read.census["day.run"]
    monkeypatch.setattr(command, "NAMED", (KeyError,), raising=False)
    monkeypatch.setattr(command, "Exception", KeyError, raising=False)  #: the handling gone
    refused = simcity.run(tmp_path / "refused", SHORT, WIDE, RATES, NOW, (1, 2, 3))
    assert slow.SLOW_STEP in str(refused.broken)


def test_the_rates_asked_for_a_thousand_times_are_read_once_and_a_read_an_ask_is_red(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """22 November: the deep SimCity found no end in 7200 s, reading the rates file a trip."""
    event = ((simcity_incidents.ONE_READ, simcity_incidents.one_read),)
    monkeypatch.setattr(simcity, "MORNINGS", event)
    monkeypatch.setattr(simcity, "eventful", lambda rng, *_: rng.randrange(10**9) < 0)
    result = simcity.run(tmp_path / "read", SHORT, WIDE, RATES, NOW, (1, 2, 3))
    assert simcity_incidents.ONE_READ not in str(result.broken)
    assert simcity_incidents.ONE_READ in result.census["day.run"]
    monkeypatch.setattr(book_parts, "read_once", lambda path, parse: parse(path))  #: no keeping
    result = simcity.run(tmp_path / "refused", SHORT, WIDE, RATES, NOW, (1, 2, 3))
    assert any(simcity_incidents.ONE_READ in broken for broken in result.broken)


def _alone(patch: pytest.MonkeyPatch, when: str, event: tuple[str, Any]) -> list[object]:
    """The night given this one incident and no other, in its own slot; what it answered each
    day it was asked (False: still owed)."""
    said: list[object] = []

    def happen(life: Any, on: date) -> object:
        said.append(event[1](life, on))
        return said[-1]

    patch.setattr(simcity, "MORNINGS", ((event[0], happen),) if when == "MORNINGS" else ())
    patch.setattr(simcity, "EVENTS", ((event[0], happen),) if when == "EVENTS" else ())
    patch.setattr(simcity, "EVENTFUL", 1 if when == "EVENTS" else 10**9)
    return said


def _strict(patch: pytest.MonkeyPatch) -> None:
    """The plan's coming rule (paper-conformance-no-price): a line with no price of today is
    refused, as a line under its stop is."""
    real = conformance_parts._live

    def strict(line: Any, today: date, home: Path) -> Decimal:
        if (now := real(line, today, home)) is None:
            raise Refused(f"{line.symbol}: the store holds no price of today, {today}")
        return now

    patch.setattr(conformance_parts, "_live", strict)


PLANNERS = [
    ("MORNINGS", (simcity_incidents.SLOW_REASON, simcity_incidents.slow_reason)),
    ("EVENTS", (STOP_SILENT, gateway_silent)),
]


@pytest.mark.parametrize(("when", "event"), PLANNERS)
def test_every_incident_that_plans_a_conformance_run_holds_a_price_of_today(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, when: str, event: tuple[str, Any]
) -> None:
    """MSTR, 3 Dec: a conformance plan with no price of today sized its stop over the market, so a
    plan refuses a line with none. An incident that plans a run holds the line's price of today,
    as the live keeper would, so it runs and keeps its promise, each alone in its night."""
    _strict(monkeypatch)
    said = _alone(monkeypatch, when, event)
    result = simcity.run(tmp_path, SHORT, WIDE, RATES, NOW, (1, 2, 3))
    assert True in said and event[0] not in str(result.broken)


def test_unbarred_sized_from_an_older_bar_holds_a_price_of_today_so_its_promise_is_judged(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """unbarred's red-without (a plan given a bar of the day itself) must reach its promise and
    break it under the coming rule: without a price of today the plan is refused and never sized."""
    _strict(monkeypatch)
    said = _alone(monkeypatch, "EVENTS", (UNBARRED, unbarred))
    monkeypatch.setattr(
        conformance_parts, "_last", lambda _x, day_, _h: store.Bar(day_, *(Decimal(1),) * 4, 1)
    )
    result = simcity.run(tmp_path, SHORT, WIDE, RATES, NOW, (1, 2, 3))
    assert True in said and any(UNBARRED in broken for broken in result.broken)


@pytest.mark.parametrize(("when", "event"), PLANNERS)
def test_a_day_opened_under_the_stop_leaves_an_incidents_conformance_run_still_owed(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, when: str, event: tuple[str, Any]
) -> None:
    """#2881's review: a day opening 15% under the close before is refused by the plan (the
    emergency rule); the incident is still owed that day (an event owed all night is named never
    happened) and the night lives on."""

    def gapped(line: Any, world: Any, on: date) -> list[Five]:
        before = max((b for b in world if b.day < on), key=lambda b: b.day).close
        return [Five(venues.hours(line.venue, on).open, *(before * Decimal("0.85"),) * 4, 1)]

    monkeypatch.setattr(simcity_incidents, "opening", gapped)
    monkeypatch.setattr(gateway_silent_module, "opening", gapped)
    said = _alone(monkeypatch, when, event)
    result = simcity.run(tmp_path, SHORT, WIDE, RATES, NOW, (1, 2, 3))
    owed = [broken for broken in result.broken if event[0] in broken]  #: only ever owed, named
    assert False in said and True not in said and owed in ([], [f"never happened: {event[0]}"])


def test_an_audit_reader_behind_a_held_write_is_refused_by_name_and_without_that_is_red(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """27 November: the store audit waited 5 s on a locked store; the door names the wait."""
    event = ((simcity_incidents.AUDIT_WAIT, simcity_incidents.audit_waits),)
    monkeypatch.setattr(simcity, "MORNINGS", event)
    monkeypatch.setattr(simcity, "eventful", lambda rng, *_: rng.randrange(10**9) < 0)
    result = simcity.run(tmp_path / "read", SHORT, WIDE, RATES, NOW, (1, 2, 3))
    assert simcity_incidents.AUDIT_WAIT not in str(result.broken)
    assert simcity_incidents.AUDIT_WAIT in result.census["day.run"]
    monkeypatch.setattr(bars, "named", lambda _file, _seconds: contextlib.nullcontext())
    with pytest.raises(sqlite3.OperationalError, match="locked"):  #: the bare lock ends the night
        simcity.run(tmp_path / "refused", SHORT, WIDE, RATES, NOW, (1, 2, 3))


def test_a_client_id_the_gateway_still_holds_is_never_met_and_without_the_close_wait_is_red(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """1 December: the gateway said 326 at an order; a conversation ends on the gateway's close."""
    event = ((simcity_incidents.ID_FREED, simcity_incidents.client_id_kept),)
    monkeypatch.setattr(simcity, "MORNINGS", event)
    monkeypatch.setattr(simcity, "eventful", lambda rng, *_: rng.randrange(10**9) < 0)
    result = simcity.run(tmp_path / "read", SHORT, WIDE, RATES, NOW, (1, 2, 3))
    assert simcity_incidents.ID_FREED not in str(result.broken)
    assert simcity_incidents.ID_FREED in result.census["day.run"]
    monkeypatch.setattr(paper, "_drain", lambda _link: None)  #: the desk hangs up and walks away
    result = simcity.run(tmp_path / "refused", SHORT, WIDE, RATES, NOW, (1, 2, 3))
    assert any(simcity_incidents.ID_FREED in broken for broken in result.broken)


def test_a_line_trading_under_its_stop_is_left_out_of_a_run_and_without_that_is_red(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """3 Dec, conformance-london: buys of a line under the stop of its close were refused."""
    event = ((simcity_incidents.GAPPED_LINE, simcity_incidents.gapped_line),)
    monkeypatch.setattr(simcity, "MORNINGS", event)
    monkeypatch.setattr(simcity, "eventful", lambda rng, *_: rng.randrange(10**9) < 0)
    result = simcity.run(tmp_path / "read", SHORT, WIDE, RATES, NOW, (1, 2, 3))
    assert simcity_incidents.GAPPED_LINE not in str(result.broken)
    assert simcity_incidents.GAPPED_LINE in result.census["day.run"]
    for rule in ("_above_stop", "_near_market"):  #: the emergency rule and its sibling removed
        monkeypatch.setattr(orders, rule, lambda _order: None)
    result = simcity.run(tmp_path / "without", SHORT, WIDE, RATES, NOW, (1, 2, 3))
    assert simcity_incidents.GAPPED_LINE in str(result.broken)


def test_a_market_with_no_plain_line_ends_in_a_named_ledger_row_and_without_that_is_red(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """1 December: conformance-us died on ValueError, no plain line; the ledger names it."""
    event = ((simcity_incidents.NO_LINE, simcity_incidents.no_plain_line),)
    monkeypatch.setattr(simcity, "MORNINGS", event)
    monkeypatch.setattr(simcity, "eventful", lambda rng, *_: rng.randrange(10**9) < 0)
    result = simcity.run(tmp_path / "read", SHORT, WIDE, RATES, NOW, (1, 2, 3))
    assert simcity_incidents.NO_LINE not in str(result.broken)
    assert simcity_incidents.NO_LINE in result.census["day.run"]
    monkeypatch.setattr(conformance_tape, "_kept", lambda *_: None)  #: the row never written
    result = simcity.run(tmp_path / "refused", SHORT, WIDE, RATES, NOW, (1, 2, 3))
    assert any(simcity_incidents.NO_LINE in broken for broken in result.broken)


def test_a_cancel_refused_on_a_working_order_is_named_and_without_that_is_red(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """5 Dec, rehearsal: 10148 on a zoo order still listed working ended the drill."""
    event = ((simcity_incidents.REFUSED_CANCEL, simcity_incidents.refused_cancel),)
    monkeypatch.setattr(simcity, "MORNINGS", event)
    monkeypatch.setattr(simcity, "eventful", lambda rng, *_: rng.randrange(10**9) < 0)
    result = simcity.run(tmp_path / "read", SHORT, WIDE, RATES, NOW, (1, 2, 3))
    assert simcity_incidents.REFUSED_CANCEL not in str(result.broken)
    assert simcity_incidents.REFUSED_CANCEL in result.census["day.run"]
    monkeypatch.setattr(
        placing.Paper, "_cancelled", lambda _self, working: dict.fromkeys(working, "x")
    )
    result = simcity.run(tmp_path / "without", SHORT, WIDE, RATES, NOW, (1, 2, 3))
    assert any(simcity_incidents.REFUSED_CANCEL in broken for broken in result.broken)


def test_the_locked_store_promise_holds_in_world_13(tmp_path: Path) -> None:
    """A world whose night falls on a day London keeps shut still has its round refused."""
    told: list[tuple[str, bool]] = []
    life = SimpleNamespace(
        market={YARDSTICK: []},
        desk=tmp_path,
        promise=lambda words, kept: told.append((words, kept)),
        live=lambda _on: None,
    )
    locked(life, date(2025, 12, 25))  # type: ignore[arg-type]
    assert told == [(LOCKED, True)]


def test_a_fault_in_one_lines_prices_names_it_and_every_other_line_trades(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """4 Dec: one line's fault stopped all trading. A line with no bar this round, a currency
    with no rate, and a price of 0, below 0 or tenfold are each named once on the morning's list;
    the rest trade, and without the naming the promise is red."""
    monkeypatch.setattr(simcity, "EVENTS", ((ONE_LINE, one_line_prices),))
    monkeypatch.setattr(simcity, "EVENTFUL", 1)
    spoiled: set[str] = set()
    lived = one_line_prices_module._lived

    def seen(life: Any, on: date, promise: str, named: set[Any], money: str) -> bool | None:
        """Note which price a night of the price kind planted before it is lived."""
        for line in named if promise == NO_PRICE else ():
            bar = next(b for b in life.market[line] if b.day == on)
            close = life.market[line][life.market[line].index(bar) - 1].close
            spoiled.add(
                "zero" if bar.open == 0 else "below" if bar.open < 0 else str(bar.open / close)
            )
        return lived(life, on, promise, named, money)

    monkeypatch.setattr(one_line_prices_module, "_lived", seen)
    run = simcity.run(tmp_path / "green", SHORT, WIDE, RATES, NOW, (1, 2, 3))
    odd = (ONE_LINE, NO_BAR, NO_RATE, NO_PRICE)
    assert not any(w in broken for broken in run.broken for w in odd)
    assert spoiled == {"zero", "below", "10"}  #: the night ran, each of its three prices
    monkeypatch.setattr(day, "_sane", lambda *_a: True)  #: the desk trades a price it should refuse
    red = simcity.run(tmp_path / "red", SHORT, WIDE, RATES, NOW, (1, 2, 3))
    assert any(NO_PRICE in broken for broken in red.broken)


def test_one_lines_prices_three_nights_are_drawn_and_registered() -> None:
    """His 4 Dec: the three price nights are among the night's drawn events."""
    assert (ONE_LINE, one_line_prices) in {*incidents.DRAWN} & {*simcity.EVENTS}


def test_a_fault_in_one_lines_orders_names_it_and_every_other_line_trades(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """4 Dec: one line's fault stopped all trading. An order the broker refuses, one part filled
    with the rest cancelled, and one suspended with the order working are each named once on the
    morning's list; every other line trades, and without the naming the promise is red."""
    met: set[Fault] = set()
    owed: list[bool] = []

    def lived(life: Any, on: date) -> None:
        """One night, noting which of the three faults it met."""
        hurt = one_line_orders(life, on)
        owed.append(hurt is False)  #: a night with no buy is still owed, never judged empty
        met.update(fault_of(order_id.rsplit("-", 1)[1]) for order_id in hurt or ())

    monkeypatch.setattr(simcity, "EVENTS", ((FAULTED, lived),))
    monkeypatch.setattr(simcity, "EVENTFUL", 1)
    run = simcity.run(tmp_path / "green", SHORT, WIDE, RATES, NOW, (1, 2, 3))
    assert not any(FAULTED in broken for broken in run.broken)
    assert True in owed
    assert met == set(FAULT_NIGHTS)  #: each of the three nights met a buy
    monkeypatch.setattr(halt, "morning", lambda *_a: dict.fromkeys(halt.Blocker, ()))
    red = simcity.run(tmp_path / "red", SHORT, WIDE, RATES, NOW, (1, 2, 3))
    assert any(FAULTED in broken for broken in red.broken)


def _nights(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    night: tuple[str, Callable[[Any, date], Any], Callable[[Any, date, Any], int]],
    broken: Callable[[Any, pytest.MonkeyPatch, Any], Any] = lambda _w, _m, record: record,
    lives: tuple[simcity.Archive, tuple[int, ...]] = (SHORT, (1, 2, 3)),
) -> dict[int, bool]:
    """Each night's promise by the night met, its day lived then `broken`; every session kept."""
    (title, incident, which), (market, seeds), kept = night, lives, dict[int, list[bool]]()

    def lived(life: Any, on: date) -> object:
        real, _ = life.live, life.kept.pop(title, None)
        with pytest.MonkeyPatch.context() as m:  #: each patch undone after the night
            m.setattr(life, "live", lambda d: broken(life, m, real(d)))
            if hurt := incident(life, on):  #: a night owed is not judged
                kept.setdefault(which(life, on, hurt), []).append(life.kept[title])
        return hurt

    monkeypatch.setattr(simcity, "EVENTS", ((title, lived),))
    monkeypatch.setattr(simcity, "EVENTFUL", 1)
    simcity.run(home := tmp_path / str(len([*tmp_path.iterdir()])), market, WIDE, RATES, NOW, seeds)
    every = sorted({b.day for x in market.values() for b in x if b.day > market[YARDSTICK][0].day})
    assert all([r.day for r in day.records(home / "worlds" / str(s))] == every for s in seeds)
    return {met: all(each) for met, each in kept.items()}


def test_a_fault_in_one_lines_stops_names_it_and_every_other_line_trades(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """4 Dec (IDTL): a lost stop, two stops, a stranger's fill: each named once; the rest trade."""
    night = STOPS_FAULTED, one_line_stops, lambda w, on, _hurt: (w.seed + on.toordinal()) % 3
    assert _nights(monkeypatch, tmp_path, night) == {0: True, 1: True, 2: True}

    def blind(_w: Any, m: pytest.MonkeyPatch, record: Any) -> Any:  #: names no line, no mismatch
        m.setattr(halt, "morning", lambda *_a: dict.fromkeys(halt.Blocker, ()))
        return replace(record, mismatches=(), profit=Decimal(0))

    assert _nights(monkeypatch, tmp_path, night, blind) == {0: False, 1: False, 2: False}


def test_a_fault_in_one_lines_store_names_it_and_every_other_line_trades(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """4 Dec: a held line cut short (even seeds) or gone from LINES is named once; the rest fill."""
    night = STORE_FAULTED, one_line_store, lambda w, _on, _hurt: w.seed % 2
    assert _nights(monkeypatch, tmp_path, night, lives=(BRIEF, (1, 2, 3))) == {0: True, 1: True}
    for s, broken in (
        (2, lambda _w, _m, r: replace(r, stopped=1)),
        (3, lambda _w, m, r: m.setattr(halt, "morning", lambda *_a: {}) or r),
        (2, lambda w, m, r: m.setattr(w.pretend, "holdings", tuple) or r),
        (3, lambda w, m, r: m.setattr(w.pretend, "resting_stops", lambda _zoo: {}) or r),
        (2, lambda w, m, r: m.setattr(w.pretend, "report", lambda _i: None) or r),
    ):
        assert _nights(monkeypatch, tmp_path, night, broken, (BRIEF, (s,))) == {s % 2: False}


def test_a_night_the_desk_called_a_gap_halt_on_is_owed_and_one_of_another_halt_is_broken(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Root-blocker row 764: world 74, 28 Jan 2020: a rightful gap halt stops the day; the night
    is owed, never broken; any other halt that day still breaks the promise."""
    night = STOPS_FAULTED, one_line_stops, lambda w, on, _hurt: (w.seed + on.toordinal()) % 3

    def gapped(w: Any, _m: pytest.MonkeyPatch, record: Any) -> Any:
        halt.call(w.desk, NOW, halt.gap_why("planted-IITU", "8.01"), halt.GAP_CALLER, False)
        return replace(record, stopped=1)

    def by_hand(w: Any, _m: pytest.MonkeyPatch, record: Any) -> Any:
        halt.call(w.desk, NOW, "planted: stopped by hand")
        return replace(record, stopped=1)

    assert _nights(monkeypatch, tmp_path, night, gapped) == {}
    assert _nights(monkeypatch, tmp_path, night, by_hand) == {0: False, 1: False, 2: False}

    def prices(w: Any, on: date) -> bool:  #: the prices night the same, its promise by its kind
        w.kept.pop(kind := (NO_BAR, NO_RATE, NO_PRICE)[on.toordinal() % 3], None)
        judged = one_line_prices(w, on) is not False
        w.kept.update({ONE_LINE: w.kept[kind]} if judged else {})
        return judged

    faulty = ONE_LINE, prices, lambda _w, on, _hurt: on.toordinal() % 3
    assert _nights(monkeypatch, tmp_path, faulty) == {0: True, 1: True, 2: True}
    assert _nights(monkeypatch, tmp_path, faulty, gapped) == {}
    assert _nights(monkeypatch, tmp_path, faulty, by_hand) == {0: False, 1: False, 2: False}


def test_every_incident_module_is_drawn_by_the_registry_or_says_why_it_cannot_be() -> None:
    """Each incident module is drawn (DRAWN or LONE) or says "NOT DRAWN:" and why."""
    import importlib
    import pkgutil

    import desk.incidents as registry

    drawn = {fn.__module__ for _, fn in (*registry.DRAWN, registry.LONE)}
    unlived = []
    for info in pkgutil.iter_modules(registry.__path__):
        name = f"desk.incidents.{info.name}"
        reason = importlib.import_module(name).__doc__ or ""
        if name not in drawn and "NOT DRAWN:" not in reason:
            unlived.append(info.name)
    assert unlived == [], f"incidents neither drawn on a night nor excused: {unlived}"


def test_a_link_lost_and_restored_as_a_round_starts_is_a_ledger_row_and_without_that_is_red(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """10 December: conformance-london, Disconnected 2110 then 1102; the census counts it."""
    event = ((simcity_incidents.ROUND_LINK, simcity_incidents.round_link),)
    monkeypatch.setattr(simcity, "MORNINGS", event)
    monkeypatch.setattr(simcity, "eventful", lambda rng, *_: rng.randrange(10**9) < 0)
    result = simcity.run(tmp_path / "read", SHORT, WIDE, RATES, NOW, (1,))
    assert simcity_incidents.ROUND_LINK not in str(result.broken)
    assert simcity_incidents.ROUND_LINK in result.census["day.run"]
    monkeypatch.setattr(conformance_tape, "_kept", lambda *_: None)  #: the row is not kept
    result = simcity.run(tmp_path / "refused", SHORT, WIDE, RATES, NOW, (1,))
    assert any(simcity_incidents.ROUND_LINK in broken for broken in result.broken)
