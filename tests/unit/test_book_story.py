"""story: each decision of the day is kept as one chain line, under the id its order and fills
carry, with the bar its signal read and the send path's answer."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path
from typing import NoReturn

import pytest
from test_day import ARCHIVE, DAYS

from desk import book, day
from desk.broker import Pretend
from desk.orders import Order, Sale, Settings


def test_every_decision_of_the_day_is_chained_to_its_order_and_the_bar_it_read(
    tmp_path: Path,
) -> None:
    on, broker = DAYS[21], Pretend(ARCHIVE, {})
    broker.open(on)
    seen = {line: tuple(b for b in bars if b.day < on) for line, bars in ARCHIVE.items()}
    sent = day.trade(tmp_path, seen, broker, Settings(Decimal(10_000)), on, {"GBP": Decimal(1)})
    chains = list(book.chains(tmp_path))
    assert chains and [c.order_id for c in chains] == [s.order_id for s in sent]
    bought = {f.order_id for f in book.fills(tmp_path)}
    for chain in chains:
        assert chain.bar_day < on
        assert (chain.filled > 0) == (chain.order_id in bought)
        assert chain.asked >= chain.filled


class _Raises(Pretend):
    def place(self, _order: Order | Sale) -> NoReturn:
        raise RuntimeError("the line went down mid-send")


def test_a_send_that_raises_still_leaves_its_chain_naming_the_order(tmp_path: Path) -> None:
    on, broker = DAYS[21], _Raises(ARCHIVE, {})
    broker.open(on)
    seen = {line: tuple(b for b in bars if b.day < on) for line, bars in ARCHIVE.items()}
    with pytest.raises(book.Alarm):
        day.trade(tmp_path, seen, broker, Settings(Decimal(10_000)), on, {"GBP": Decimal(1)})
    kept = list(book.chains(tmp_path))
    assert kept and kept[-1].blocker == book.SENDING and kept[-1].order_id and kept[-1].strategy


def test_a_ledger_holding_an_intraday_fill_on_an_unquoted_line_still_prices_whole_and_a_new_intraday_fill_pays_its_quoted_spread(  # noqa: E501 -- the box's named check
    tmp_path: Path,
) -> None:
    from datetime import date

    from desk import book_fills
    from desk.broker import Fill
    from desk.lines import LINES
    from desk.orders import QUOTED, Charges, is_intraday

    by = {line.symbol: line for line in LINES}
    quoted, bare = by["ISF"], by["3LGO"]
    assert quoted.symbol in QUOTED and bare.symbol not in QUOTED
    on, one = date(2026, 12, 1), Decimal(1)
    ids = {"intraday": "20261201-opening_range_15m-{}-1000", "daily": "20261201-sma-{}"}
    for kind, tag in (("intraday", "B"), ("daily", "")):
        for line in (quoted, bare):
            name = ids[kind].format(line.symbol) + tag
            book._record(tmp_path, [Fill(f"{name}.01", name, line.symbol, 100, Decimal(10), on)])
    book.record_rates(tmp_path, on, {"GBP": one})
    priced = book_fills._priced(tmp_path, (quoted, bare))  # noqa: SLF001

    def priced_at(fill: Fill) -> Charges:
        assert (both := priced(fill, 100)) is not None
        return both[1]

    spread = {f.order_id: priced_at(f).spread for f in book.fills(tmp_path)}
    assert len(spread) == 4
    for tail in ("-stop", "-r1-stop", "-tp1-d20261201"):
        assert is_intraday("20261201-opening_range_15m-ISF-1000B" + tail)
    assert not is_intraday("20261201-sma-ISF-stop")
    assert spread["20261201-opening_range_15m-ISF-1000B"] == QUOTED["ISF"] * 1000
    assert spread["20261201-sma-ISF"] != QUOTED["ISF"] * 1000
    assert spread["20261201-opening_range_15m-3LGO-1000B"] == spread["20261201-sma-3LGO"]
