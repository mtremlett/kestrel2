"""The Turtles' first system in our daily form: a 20-day breakout, passed over after a winner."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import card_rows
from lab.block_own import own_parts
from lab.block_own_turtle_one import TURTLE_ONE_BLOCKS

FUNDS = {"T4-1-GLD": "GLD", "T4-1-SPY": "SPY", "T4-1-TLT": "TLT"}  #: each row and its fund
Told = tuple[int, str]  #: the first day at a price, and the price, kept until the next told
Shape = tuple[str, str, str, str]  #: a day's open, high, low and close
#: a breakout of day 60 climbs to 112 and is sold at 109 on day 75, over the 103 it was met at
WON: list[Told] = [(1, "100"), (60, "103"), (61, "106"), (62, "109"), (63, "112"), (75, "109")]
#: the same breakout falls to its stop the next day
LOST: list[Told] = [(1, "100"), (60, "103"), (61, "98")]
#: a break of the 20 days' low on day 60 falls to 88 and is bought back at 91 on day 75
WON_BELOW: list[Told] = [(1, "100"), (60, "97"), (61, "94"), (62, "91"), (63, "88"), (75, "91")]


def _held(name: str, told: list[Told], last: int, shapes: dict[int, Shape] | None = None) -> str:
    """The days, the first being 1, to `last`, after whose closes the row is in, as from-to; each
    day opens and closes at its price and swings one each way, but those of `shapes`."""
    bars, closes = [], dict(told)
    close = ""
    for n in range(1, last + 1):
        close = closes.get(n, close)
        flat = (close, f"{Decimal(close) + 1}", f"{Decimal(close) - 1}", close)
        opened, high, low, end = (Decimal(part) for part in (shapes or {}).get(n, flat))
        bars.append(Bar(date(2018, 1, 1) + timedelta(n), opened, high, low, end, 1000))
    wants = card_rows.one(name).asked([bars], tuple(bar.day for bar in bars))[:, 0].tolist()
    assert set(wants) <= {0.0, 1.0}
    days = [n for n, share in enumerate(wants, 1) if share]
    starts = [n for n in days if n - 1 not in days]
    ends = [n for n in days if n + 1 not in days]
    return " ".join(f"{a}-{b}" for a, b in zip(starts, ends, strict=True))


def test_a_twenty_day_breakout_is_bought_unless_the_last_one_won() -> None:
    """The buy, the sale, the breakout passed over, the 55-day one that is not, and the stop."""
    assert TURTLE_ONE_BLOCKS.items() <= own_parts().items(), "its parts never joined the one list"
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert FUNDS.keys() <= names, f"pages with no row: {sorted(FUNDS.keys() - names)}"
    for name, fund in FUNDS.items():
        row = card_rows.one(name)
        assert (row.lines, row.reads, row.fill) == ((fund,), (fund,), "next_open")
        _the_rule(name)
        _the_stop(name)
        _the_day_a_paper_trade_ends(name)


def _the_rule(name: str) -> None:
    """Which breakouts are bought, by how the one before them ended."""
    assert _held(name, [(1, "100"), (55, "103")], 55) == "", "bought before 55 days were known"
    assert _held(name, [(1, "100"), (56, "103")], 56) == "56-56"
    assert _held(name, WON, 99) == "60-74", "not sold under the ten days' low"
    assert _held(name, [*LOST, (86, "100")], 86) == "60-60 86-86", "passed over after a loser"
    assert _held(name, [*WON, (100, "111")], 100) == "60-74", "bought after a winner"
    failsafe = [*WON, (100, "111"), (101, "114")]
    assert _held(name, failsafe, 101) == "60-74 101-101", "the 55 days' high passed over"
    assert _held(name, [*WON, (129, "111")], 129) == "60-74", "fewer than 55 days looked back"
    assert _held(name, [*WON, (130, "111")], 130) == "60-74 130-130", "more than 55"
    spike: Shape = ("100", "105", "99", "100")
    assert _held(name, [(1, "100"), (60, "103")], 60, {39: spike}) == "60-60", "more than 20"
    assert _held(name, [(1, "100"), (60, "103")], 60, {40: spike}) == "", "fewer than 20"
    skipped_lost = [*WON, (100, "111"), (112, "109"), (133, "110")]
    assert _held(name, skipped_lost, 133) == "60-74 133-133", "one passed over never counted"
    assert _held(name, [*WON_BELOW, (100, "93")], 100) == "", "a winner downwards never counted"


def _the_day_a_paper_trade_ends(name: str) -> None:
    """The other side's breakout comes after the end on that day: judged by it, and followed."""
    fell: dict[int, Shape] = {100: ("109", "110", "107", "109")}
    turned = [*WON, (101, "111")]
    assert _held(name, turned, 101, fell) == "60-74 101-101", "a loser downwards not yet counted"
    both: dict[int, Shape] = {101: ("109", "112.5", "100", "109")}
    assert _held(name, [*WON, (100, "111")], 101, both) == "60-74", "an end up put before the high"
    won: list[Told] = [*WON_BELOW[:5]]
    wide: dict[int, Shape] = {84: ("88", "100", "87", "88")}
    assert _held(name, won, 84, wide) == "", "a winner downwards not yet counted"
    ran = [*turned, (102, "125"), (113, "120"), (140, "123")]
    assert _held(name, ran, 140, fell) == "60-74 101-112", "the breakout up never followed"
    sank = [*LOST, (62, "94"), (63, "90"), (64, "86"), (80, "95"), (81, "89"), (110, "93")]
    assert _held(name, sank, 110) == "60-60", "the breakout down never followed"


def _the_stop(name: str) -> None:
    """Two N under the level beaten, N being 2: 97 under 101, and under the open when over it."""
    calm: list[Told] = [(1, "100")]
    bought: dict[int, Shape] = {60: ("100", "101.01", "99", "100")}
    assert _held(name, calm, 60, bought) == "60-60"
    assert _held(name, calm, 61, bought | {61: ("100", "101", "98.99", "100")}) == "60-60"
    gapped: dict[int, Shape] = {60: ("110", "111", "109", "110")}
    assert _held(name, calm, 61, gapped | {61: ("110", "111", "106.01", "110")}) == "60-61"
    assert _held(name, calm, 61, gapped | {61: ("110", "111", "106", "110")}) == "60-60"
    beaten: dict[int, Shape] = {101: ("112", "113.5", "111.5", "113")}
    later = [*WON, (100, "111"), (102, "113")]
    assert (
        _held(name, later, 102, beaten | {102: ("113", "113", "108.5", "113")}) == "60-74 101-101"
    )
    assert (
        _held(name, later, 102, beaten | {102: ("113", "113", "108.9", "113")}) == "60-74 101-102"
    )
