"""A local Stooq file's daily bars as a backfill source: only the rows it marks OK, a line with no
file refused by the file's name, and a day the broker lacks taken from it before the archive."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from functools import partial
from pathlib import Path

import pyarrow as pa  # type: ignore[import-untyped]  # ships no stubs
import pyarrow.parquet as pq  # type: ignore[import-untyped]  # ships no stubs
import pytest

from desk import backfill, bars, daily_local
from desk.bars import Source
from desk.lines import Line
from desk.store import Bar, Refused
from lab import headstart_days

BA, XX = Line("BA", "US", "USD", 1), Line("XX", "US", "USD", 1)
IITU = Line("IITU", "LSE", "GBP", 1)  #: Stooq quotes it in pence, the desk holds it in pounds
DAYS = (date(2025, 10, 22), date(2025, 10, 23), date(2025, 10, 24))
TODAY = date(2026, 11, 17)


def _folder(tmp_path: Path) -> Path:
    """stooq_store's daily file of BA, three sessions, the middle one marked spoilt."""
    file = tmp_path / "stooq/freq=d/market=us/ticker=BA.US/part.parquet"
    file.parent.mkdir(parents=True)
    close = [10.0, 99.0, 10.5]
    cols = {"ts": [datetime(d.year, d.month, d.day) for d in DAYS], "volume": [9, 9, 9]}
    prices = dict.fromkeys(("open", "high", "low", "close"), close)
    pq.write_table(pa.table({**cols, **prices, "row_state": ["OK", "SPIKE", "OK"]}), file)
    return tmp_path / "stooq"


def test_local_stooq_reads_only_ok_rows_and_refuses_a_missing_file_by_name(
    tmp_path: Path,
) -> None:
    ask = daily_local.ask(partial(headstart_days.stooq_rows, folder=_folder(tmp_path)))
    first = ask(BA, DAYS[0])
    assert isinstance(first, list) and [bar.close for bar in first] == [10]
    assert ask(BA, DAYS[1]) == []  # the spoilt row never answers
    missing = ask(XX, DAYS[0])
    assert isinstance(missing, Refused) and "ticker=XX.US" in missing.reason


def test_a_day_the_broker_lacks_is_taken_from_the_local_file_before_the_archive(
    tmp_path: Path,
) -> None:
    path = tmp_path / bars.LIVE
    price = Decimal("10")
    with bars.writing(path) as held:
        held.days(BA, [Bar(DAYS[0], price, price, price, price, 9)])
    local = daily_local.ask(partial(headstart_days.stooq_rows, folder=_folder(tmp_path)))
    asks = backfill.ordered(
        lambda *_: Refused("no data"), lambda *_: pytest.fail("archive asked"), local
    )
    wrote, named = backfill.fill(path, [(BA, DAYS[2])], asks, TODAY)
    assert wrote == [f"BA {DAYS[2]}: {Source.STOOQ_DAILY.value}"] and not named


def test_only_the_readers_own_refusal_is_a_refusal_any_other_fault_is_loud() -> None:
    def broken(line: Line) -> list[Bar]:
        raise ValueError(f"{line.symbol}: a row the reader cannot parse")

    with pytest.raises(ValueError, match="cannot parse"):
        daily_local.ask(broken)(BA, DAYS[0])


def test_the_registers_stooq_store_answers_the_gap_filler_a_day_by_its_ok_row(
    tmp_path: Path,
) -> None:
    register = tmp_path / "data_register.md"
    register.write_text(f"| IMPORT | `{_folder(tmp_path)}` |\n", encoding="utf-8")
    ask = headstart_days.local(register, tmp_path / bars.LIVE)
    assert [b.close for b in ask(BA, DAYS[0])] == [10]  # type: ignore[union-attr]
    assert ask(BA, DAYS[1]) == []  # the spoilt row never answers


def _london(tmp_path: Path, close: float) -> Path:
    """stooq_store's daily file of IITU, the three sessions at one close, all marked OK."""
    file = tmp_path / "stooq/freq=d/market=uk/ticker=IITU.UK/part.parquet"
    file.parent.mkdir(parents=True)
    cols = {"ts": [datetime(d.year, d.month, d.day) for d in DAYS], "volume": [9, 9, 9]}
    prices = dict.fromkeys(("open", "high", "low", "close"), [close] * 3)
    pq.write_table(pa.table({**cols, **prices, "row_state": ["OK"] * 3}), file)
    return tmp_path / "stooq"


@pytest.mark.parametrize("close", [3544.0, 35.44])
def test_a_london_line_is_written_in_the_pounds_the_broker_holds_it_in_pence_or_not(
    tmp_path: Path, close: float
) -> None:
    path, held = tmp_path / bars.LIVE, Decimal("35.44")
    with bars.writing(path) as kept:
        kept.days(IITU, [Bar(DAYS[0], held, held, held, held, 9)])
    register = tmp_path / "data_register.md"
    register.write_text(f"| IMPORT | `{_london(tmp_path, close)}` |\n", encoding="utf-8")
    asks = backfill.ordered(
        lambda *_: Refused("no data"),
        lambda *_: pytest.fail("archive asked"),
        headstart_days.local(register, path),
    )
    wrote, named = backfill.fill(path, [(IITU, DAYS[2])], asks, TODAY)
    assert wrote == [f"IITU {DAYS[2]}: {Source.STOOQ_DAILY.value}"] and not named
    assert bars.daily(path, IITU)[-1].close == held


def test_a_london_line_whose_unit_no_held_day_proves_is_refused_by_name(tmp_path: Path) -> None:
    register = tmp_path / "data_register.md"
    register.write_text(f"| IMPORT | `{_london(tmp_path, 3544.0)}` |\n", encoding="utf-8")
    got = headstart_days.local(register, tmp_path / bars.LIVE)(IITU, DAYS[2])
    assert isinstance(got, Refused) and "IITU" in got.reason and "unit" in got.reason
