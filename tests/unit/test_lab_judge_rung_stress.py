"""The stress rung of the new ladder: a line held through a true 70% fall refuses the strategy."""

from collections.abc import Iterator

import numpy as np
import pytest

from lab import judge, judge_rung, judge_rung_stress, judge_strategies
from lab.judge_book import FULL, How
from lab.judge_holdings import Holdings
from lab.worlds import YEAR


def test_a_market_where_one_line_truly_falls_seventy_per_cent_is_refused_by_the_stress_rung_alone() -> (  # noqa: E501 - the card names this check
    None
):
    """The stress rung, in its own file and place, owns only the planted market where one line
    falls 70% in five calm sessions; the door's own check finds its frozen answers right, and it
    refuses that market on every seed tried; one holding it a day late passes."""
    stress = {p.rung.name: p for p in judge_rung.discover()}["stress"]
    assert stress.owns == {"fall": "stress"}
    assert judge.DOOR_COLUMNS["stress"][1]["fall"].passes is False
    assert judge.faults(stress.rung, judge.DOOR_COLUMNS["stress"]) == []
    marks = dict(stress.rung.marks)
    fall = judge.PLANTED["fall"]
    assert not any(stress.rung.judge(judge.market(s, fall), marks) for s in range(5))
    prices, held = judge.market(0, fall).prices, np.zeros((10, 20 * YEAR), dtype=bool)
    held[4, 6 * YEAR - 1 : 6 * YEAR + 4] = True  #: line 4 held at the closes before its five falls
    assert not judge_rung_stress.stands(prices, held, marks)
    assert judge_rung_stress.stands(prices, np.roll(held, 1, axis=1), marks)  #: a day late: 62%


def test_a_true_seventy_per_cent_fall_of_one_line_is_refused_by_the_stress_rung_alone_and_the_board_asks_it() -> (  # noqa: E501 - the card names this check
    None
):
    """The board asks the stress rung (`judge.WRITTEN`) and the door owns the fall by it; the
    no-edge market (its broad crashes in it) and a true edge pass on five seeds of five."""
    rung = judge_rung_stress.placed().rung
    assert rung in judge.WRITTEN and judge.OWNER["fall"] == "stress"
    marks = dict(rung.marks)
    for kind in ("none", "edge-1.0"):
        assert all(rung.judge(judge.market(s, judge.PLANTED[kind]), marks) for s in range(5))


@pytest.fixture(autouse=True)
def _forgets() -> Iterator[None]:
    """No made-up card outlives its test."""
    yield
    judge_strategies.REGISTERED.clear()


def _asked(closes: list[int], how: How | None, held: slice) -> tuple[bool, float]:
    """The rung's answer and the worst share kept, for one line held through these sessions."""
    line = np.array(closes, dtype=np.int64)
    grid = np.column_stack([line, np.full(len(line), 10_000)])
    decided = np.zeros(grid.shape, dtype=np.int64)
    decided[held.start - 1 : held.stop - 1, 0] = FULL * 9 // 10  #: held from the day after
    judge_strategies.register("card", grid, decided, how=how)
    h = Holdings("card", grid, ())
    return judge_rung_stress.holdings(h, {"most": 0.65}), judge_rung_stress.worst(h)


def _opens(closes: list[int], day: int, price: int) -> How:
    """Trades at the open: each day's own close, but for one day's price."""
    line = np.array(closes, dtype=np.int64)
    line[day] = price
    return How(fills=np.column_stack([line, np.full(len(line), 10_000)]))


def test_a_next_open_line_is_charged_its_fall_from_its_own_fill_to_its_own_sale() -> None:
    """Bought at an open of 100 that closed at 40 and at 32 four days on, it lost 68% though its
    closes fell 20%: refused. Sold at an open of 100 on the day it closed at 30, it lost nothing
    though its closes fell 70%: passed. The same holdings traded at closes answer as before."""
    bought = [3600] * 5 + [4000, 3800, 3600, 3400, 3200] + [3200] * 5
    passed, kept = _asked(bought, _opens(bought, 5, 10_000), slice(5, 10))
    assert not passed and kept == pytest.approx(0.32)
    passed, kept = _asked(bought, None, slice(5, 10))
    assert passed and kept == pytest.approx(0.8)
    sold = [10_000] * 10 + [3000] * 5
    assert _asked(sold, _opens(sold, 10, 10_000), slice(5, 10)) == (True, 1.0)
    passed, kept = _asked(sold, None, slice(5, 10))
    assert not passed and kept == pytest.approx(0.3)


def test_a_line_sold_at_an_open_far_under_a_close_it_was_held_at_is_refused() -> None:
    """Closed at 100 on its second day, at 31 on its sixth and sold at 30 at the next open: 70% gone
    in five sessions, though from no fill, nor over six sessions held, did it lose that much."""
    closes = [4000] * 5 + [10_000, 8000, 6000, 4500, 3100] + [3100] * 5
    fills = np.column_stack([closes, np.full(len(closes), 10_000)])
    fills[5, 0], fills[10, 0] = 4000, 3000  #: it opened that second day at 40
    passed, kept = _asked(closes, How(fills=fills), slice(4, 10))
    assert not passed and kept == pytest.approx(0.3)


def test_a_next_open_line_held_on_through_a_fall_from_close_to_close_is_refused() -> None:
    """Opens that never move hide no fall a held line's closes truly had."""
    closes = [10_000] * 7 + [9000, 7000, 5000, 4000, 3000] + [3000] * 4
    #: its opens lose nothing, and from an open to the fifth close it keeps 60%
    fills = np.column_stack([np.full(len(closes), 5000)] * 2)
    assert not _asked(closes, How(fills=fills), slice(4, 15))[0]


@pytest.mark.parametrize("sessions", [1, 2, 3, 4, 5])
@pytest.mark.parametrize("at_opens", [False, True])
def test_a_fall_over_the_mark_is_refused_however_short_the_hold(
    sessions: int, at_opens: bool
) -> None:
    """RB-1055: a price of 100 is 30 the next day. A line held one to five closes across that night
    lost 70% and is refused, at closes and at opens; the same hold ended the night before, or begun
    the night after, lost nothing and passes, as does a hold across a fall of 64%."""
    for after, passes in ((3000, False), (3600, True)):
        closes = [10_000] * 10 + [after] * 10
        how = _opens(closes, 0, 10_000) if at_opens else None
        #: traded at the open, a sale that day is at the fallen price: held to it, it fell
        assert _asked(closes, how, slice(10 - sessions, 10))[0] is passes, after
        assert _asked(closes, how, slice(9 - sessions, 9)) == (True, 1.0)
        assert _asked(closes, how, slice(11, 11 + sessions)) == (True, 1.0)
