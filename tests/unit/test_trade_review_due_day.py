"""trade_review: a daily order is due on its market's next session after the day in its name, and
each message names the limits it did not check."""

from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from test_running import _desk
from test_running_say_review import unhurried

from desk import book, gateway, messenger, running, trade_review
from desk.broker import Fill
from desk.store_parts import Bar

DECIDED, EVE, TUESDAY = date(2026, 12, 23), date(2026, 12, 24), date(2026, 12, 29)
LIMITS = ("room", "open risk", "underlying market", "loss limits", "risk a trade", "not checked")
TOLD = "📋 This week 0 kept their rules and 2 broke them; the cause that most often came first: "

patient = pytest.fixture(autouse=True)(unhurried)


def _evening(root: Path, day: date, *, first: bool = False, said: str = "") -> list[str]:
    """What the desk's own evening step sends on a day. Its ledger (written at the first) holds
    two trades decided on 23 December and bought on the 24th, their sales decided on the 24th and
    filled on the 29th: London's next session after its Christmas, and New York's second, since it
    traded on the 28th. said: a week's words already sent to him on 31 December."""
    price = {"IITU": Decimal(37), "AAPL": Decimal(100)}
    bars = {s: [Bar(d, p, p, p, p, 10**7) for d in (EVE, TUESDAY)] for s, p in price.items()}
    desk, post = _desk(root, IITU=bars["IITU"], AAPL=bars["AAPL"])
    if first:
        rows, fills = ["order_id,shares,price,rate,stop,cost,at_risk,counted"], list[Fill]()
        for on in (EVE, TUESDAY):
            book.record_rates(root, on, {"GBP": Decimal(1), "USD": Decimal("0.75")})
        for symbol, p in price.items():
            bought, sold = f"{DECIDED:%Y%m%d}-rsi2-{symbol}", f"{EVE:%Y%m%d}-rsi2-{symbol}-sale"
            rows.append(f"{bought},2,{p},1,{p - 4},{2 * p},8,{p}")
            fills.append(Fill(f"b{symbol}.01", bought, symbol, 2, p, EVE))
            fills.append(Fill(f"s{symbol}.01", sold, symbol, -2, p, TUESDAY))
        (root / "sizes.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")
        #: London's sale alone has the close it was decided on kept, so its cost is judged
        sale = f"{EVE:%Y%m%d}-rsi2-IITU-sale"
        made = book.intend(root, sale, ("rsi2", "IITU", EVE), bars["IITU"][0])
        book.chain(root, made, book.Sent(sale, 2, None))
        book._record(root, sorted(fills, key=lambda f: f.day))
    now = datetime(day.year, day.month, day.day, 21, 50, tzinfo=UTC)
    if said:
        at = datetime(2026, 12, 31, 21, 5, tzinfo=UTC)
        messenger.send(root, at, "week 2026-12-31", said, post)
        post.reset_mock()
        post.side_effect = range(200, 299)
    running._say(desk, now, gateway.Known(gateway.State.READY, "ready"))
    return [str(c.args[0]) for c in post.call_args_list]


def _week(said: list[str]) -> str:
    """The one weekly message among them."""
    (week,) = [s for s in said if s.startswith("📋")]
    return week


def test_trade_review_due_day_is_the_markets_next_session_and_unchecked_limits_are_named(
    tmp_path: Path,
) -> None:
    said = _evening(tmp_path / "told", TUESDAY, first=True)
    (london,) = [s for s in said if "IITU closed" in s]
    (york,) = [s for s in said if "AAPL closed" in s]
    assert "rules kept" in london and "late" not in london, london
    assert "broken - left late" in york and "entered" not in york, york
    week = _week(_evening(tmp_path / "told", date(2026, 12, 31)))
    assert "1 kept their rules and 1 broke them" in week and "left late" in week, week
    for words in (london, york, week):
        assert [x for x in LIMITS if x not in words.lower()] == [], words
    assert "sale's cost" in york and "cost" not in london, (york, london)
    after = _week(_evening(tmp_path / "told", date(2027, 1, 8)))
    assert "wrong" not in after, f"the earlier count was right: {after}"

    _evening(tmp_path / "unsent", TUESDAY, first=True)
    unsent = _week(_evening(tmp_path / "unsent", date(2027, 1, 8)))
    assert "wrong" not in unsent, f"he was never sent the false count: {unsent}"

    _evening(tmp_path / "false", TUESDAY, first=True)
    right = _week(_evening(tmp_path / "false", date(2027, 1, 8), said=TOLD + "entered late."))
    assert "31 Dec" in right and "wrong" in right, f"the false count was not put right: {right}"
    assert "1 kept their rules and 1 broke them" in right, right
    again = _week(_evening(tmp_path / "false", date(2027, 1, 15)))
    assert "wrong" not in again and "31 Dec" not in again, f"said a second time: {again}"


@pytest.mark.parametrize(
    ("symbol", "sale", "causes"),
    [
        ("IITU", "20261224-goflat-IITU-1", ()),
        ("IITU", "20261223-goflat-IITU", ()),  #: go flat: its exit is not judged
        ("IITU", "20261223-rsi2-IITU-sale", ("left late",)),
        ("IITU", "20261229-rsi2-IITU-sale", ("left early",)),
        ("IITU", "20261229-buyback-IITU", ()),
        ("IITU", "20261229-stranger-IITU", ()),
        ("IITU", "20261229-rsi2-IITU-1500S", ()),
        ("NOSUCH", "20261224-rsi2-NOSUCH-sale", None),
        ("IITU", "20991224-rsi2-IITU-sale", None),
        ("IITU", "byhand", None),  #: no strategy in the name: not judged, never a crash
    ],
)
def test_each_kind_of_order_has_its_own_due_day_and_an_unknown_line_none(
    tmp_path: Path, symbol: str, sale: str, causes: tuple[str, ...] | None
) -> None:
    """Bought on time on the 24th and gone on the 29th, under each name a closing order has."""
    bought, p = f"20261223-rsi2-{symbol}", Decimal(37)
    (tmp_path / "sizes.csv").write_text(f"h\n{bought},2,37,1,33,74,8,37\n", encoding="utf-8")
    fills = [Fill("b.01", bought, symbol, 2, p, EVE), Fill("s.01", sale, symbol, -2, p, TUESDAY)]
    book._record(tmp_path, fills)
    line = trade_review.judged(tmp_path, fills[1], fills[0])
    assert (line and line.causes) == causes, line
