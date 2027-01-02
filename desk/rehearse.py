"""rehearse - A STRETCH OF A PLANTED DAY LIVED THROUGH THE DESK'S OWN STEP (root blocker 560).
running.step is called every five minutes from start up to, not including, end, on that fixed
clock alone; no step is imitated. A failed step is kept with its moment, error kind and words (a
lost round if a market was open), and the orders that may have reached the broker and the day's
verdict are read. As a command: which of DECEMBER's faults (22 Dec review) a rehearsal lives."""

from __future__ import annotations

import logging
import sys
from dataclasses import dataclass, replace
from datetime import datetime

from desk import book, day_told, halt, running, venues
from desk.book_fills import positions
from desk.command import EVERY  #: how often the runner asks the desk for a step
from desk.day_parts import records
from desk.running_notes import VENUES, Desk

PARKING = running.LINES_PARKED.split("{}")[1]  #: the words of its message parking lines
GATE_FAULTS = 15  #: the faults of December's eighteen the A-GATE asks the rehearsals to live
_STEP = "tests/unit/test_running"  #: where the scenes of the desk's own step stand
_DARK = (  #: the zoo's order with no gateway to take it, lived both ways the link is lost
    "tests/unit/test_rehearse_december_zoo.py::test_a_zoo_order_the_gateway_cannot_take_is_"
    "told_and_goes_at_the_next_round"
)
_LEDGER = (  #: one scene lives both ledger faults, 7 and 10
    "tests/unit/test_rehearse_december_ledger.py::test_a_ledger_sold_short_and_a_day_with_no_"
    "profit_are_told_and_the_other_line_still_trades"
)
_GATEWAY = (  #: one scene lives both gateway faults, 4 and 5
    "tests/unit/test_rehearse_december_gateway.py::test_a_gateway_shut_three_hours_then_a_"
    "refused_cancel_and_a_stray_stop_are_told_by_name"
)
_FIVE = "tests/unit/test_rehearse_december_fifteen.py::test_"  #: one scene each, below
_STOPS = f"{_FIVE}two_stops_on_one_line_are_named_and_the_other_line_is_still_bought"
_NO_BAR = f"{_FIVE}a_line_with_no_bar_is_named_and_a_read_that_times_out_costs_one_round"
_UNBOOKED = f"{_FIVE}an_order_tests_unbooked_shares_are_booked_once_over_three_mornings"
_ZOO = f"{_FIVE}a_zoo_rule_with_no_fresh_bar_says_it_judged_none"
_INDEX = f"{_FIVE}an_index_far_under_its_average_refuses_no_daily_buy_of_the_desks"
_PENCE = (
    "tests/unit/test_rehearse_december_prices.py::test_a_close_told_in_pence_is_no_false_red_"
    "and_a_store_a_hundred_times_out_still_is_red"
)
_SESSION = (
    "tests/unit/test_rehearse_december_prices.py::test_prices_are_collected_for_the_session_"
    "just_ended_and_the_monday_check_reads_them"
)


@dataclass(frozen=True)
class Fault:
    """One of December's real paper faults, and the one test that lives it."""

    number: int  #: its row in the review of 22 December
    words: str  #: the fault in plain words
    scene: str = ""  #: "file::test" living it through the desk's step or send; "" if none does


DECEMBER = (
    Fault(1, "1 Dec: a zoo order failed, the gateway unable to connect", _DARK),
    Fault(2, "4 Dec: two stops on one line stopped the rounds", _STOPS),
    Fault(
        3,
        "4 to 18 Dec: a lost link or data farm failed rounds",
        f"{_STEP}.py::test_a_step_that_fails_tells_him_once_and_is_an_error_and_a_silent_"
        "gateway_is_his",
    ),
    Fault(4, "5 Dec: the gateway refused for three hours, and a cancel was refused", _GATEWAY),
    Fault(5, "7 Dec: the pre-flight was not ready, a stop's shares not the holding's", _GATEWAY),
    Fault(6, "7 and 8 Dec: no US bars were held, and reads timed out", _NO_BAR),
    Fault(7, "8 Dec: the ledger sold more than it bought, and rounds failed", _LEDGER),
    Fault(
        8,
        "15 Dec: an order test's buy timed out and was left unbooked",
        "tests/unit/test_rehearse_stalls.py::test_shares_a_timed_out_order_test_left_"
        "unbooked_go_to_its_own_book_never_the_desks",
    ),
    Fault(9, "16 to 18 Dec: unbooked order-test shares left three mornings not clean", _UNBOOKED),
    Fault(10, "18 to 21 Dec: the loss limit could not be judged after a withheld day", _LEDGER),
    Fault(11, "21 Dec: a price check went falsely red, pence set against pounds", _PENCE),
    Fault(
        12,
        "21 Dec: a sale was accepted and never filled, and London's order tests stopped",
        "tests/unit/test_rehearse_december_unfilled_sale.py::test_a_sale_accepted_and_never_"
        "filled_twice_never_stops_londons_order_tests",
    ),
    Fault(13, "21 Dec: the zoo rules judged nothing, with no fresh bar", _ZOO),
    Fault(
        14,
        "21 and 22 Dec: a history fill held the price store locked",
        "tests/unit/test_rehearse.py::test_a_rehearsal_counts_the_rounds_lost_while_the_"
        "price_store_is_locked_and_the_market_open",
    ),
    Fault(15, "22 Dec: prices were collected for the wrong session", _SESSION),
    Fault(
        16,
        "22 Dec: one undelivered phone message failed a round",
        f"{_STEP}_phone.py::test_every_trading_step_is_done_whatever_his_phone_does_and_"
        "each_message_goes_once",
    ),
    Fault(17, "18 Dec on: the index filter refused the buys, leaving days with no order", _INDEX),
    Fault(
        18,
        "19 Dec: orders an order test left resting stood at the desk's first step",
        f"{_STEP}.py::test_an_order_test_leftover_is_cancelled_by_the_days_first_step_"
        "before_any_order",
    ),
)


@dataclass(frozen=True)
class Lived:
    """What a rehearsed stretch did, as the desk itself wrote it."""

    steps: int  #: the steps lived, failed ones among them
    faults: tuple[tuple[datetime, str], ...]  #: each failed step's moment and "Kind: words"
    sent: tuple[str, ...]  #: the order ids the book says may have reached the broker, in order
    counted: bool  #: the start's day has a record and it counts; no record does not count
    told: tuple[str, ...]  #: every message the desk sent him in the stretch, in order
    booked: dict[str, int]  #: the shares its book holds by line once the stretch is over
    stopped: tuple[str, ...]  #: the reason of each halt the desk's record holds in force at the end
    parked: tuple[str, ...]  #: the messages of told that park lines, whole
    uncounted: str  #: why the start's day did not count, or that it has no record; "" if it counts

    @property
    def lost(self) -> tuple[datetime, ...]:
        """The rounds lost, in order: each failed step's moment with London or New York open."""
        return tuple(at for at, _ in self.faults if any(venues.open_at(v, at) for v in VENUES))


def lived(desk: Desk, start: datetime, end: datetime) -> Lived:
    """Live the desk's own step at every five minutes from start, up to but not including end."""
    if end <= start:
        raise ValueError(f"a rehearsal from {start} to {end} lives no step: its end must be later")
    faults: list[tuple[datetime, str]] = []
    told: list[str] = []

    def post(text: str) -> int:
        told.append(text)
        return real.post(text)

    real, desk = desk, replace(desk, post=post)
    before, steps, now = book.reached(desk.root), 0, start
    while now < end:
        try:
            running.step(desk, now)
        except Exception as failed:
            logging.exception("the rehearsed step at %s failed; the next is lived", now)
            faults.append((now, f"{type(failed).__name__}: {failed}"))
        steps, now = steps + 1, now + EVERY
    went = [x.order_id for x in book.chains(desk.root) if x.order_id not in before]
    sent = tuple(name for name in went if name in book.reached(desk.root))
    kept = [r for r in records(desk.root) if r.day == start.date()]
    stopped = tuple(h.why for h in halt.in_force(desk.root))
    counts = bool(kept) and kept[-1].counts
    why = day_told.lost(desk.root, kept[-1]) if kept else f"{start:%a %d %b} has no record"
    held, parked = positions(desk.root), tuple(w for w in told if PARKING in w)
    return Lived(steps, tuple(faults), sent, counts, tuple(told), held, stopped, parked, why)


def main() -> int:
    """Say how many of December's faults are lived and name the rest; 1 while under the mark."""
    missing = [f for f in DECEMBER if not f.scene]
    lived_ = len(DECEMBER) - len(missing)
    said = f"The rehearsals live {lived_} of {len(DECEMBER)} December faults; {GATE_FAULTS} needed."
    rest = [f"No rehearsal: {fault.number}. {fault.words}" for fault in missing]
    sys.stdout.write("".join(f"{line}\n" for line in (said, *rest)))
    return int(lived_ < GATE_FAULTS)


if __name__ == "__main__":
    raise SystemExit(main())
