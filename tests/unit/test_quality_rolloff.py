"""The monitor's roll-off: only what the store already holds is deleted or listed safe."""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path

import test_quality as tq

from desk import bars, quality, quality_rolloff
from desk.spans import Timed


def test_rolloff_deletes_only_a_byte_identical_copy_and_lists_the_rest(tmp_path: Path) -> None:
    old, kept = tmp_path / "old", tmp_path / "kept"
    (old / "sub").mkdir(parents=True)
    (kept / "sub").mkdir(parents=True)
    for folder, name, text in (
        (old, "a.csv", "1"), (kept, "a.csv", "1"), (old, "b.csv", "1"), (kept, "b.csv", "2"),
        (old, "sub/c.csv", "3"), (old, "sub/d.csv", "4"), (kept, "sub/d.csv", "4"),
    ):  # fmt: skip
        (folder / name).write_text(text, "utf-8")
    deleted, listed = quality_rolloff.rolloff(old, kept)
    assert [p.name for p in deleted] == ["a.csv", "d.csv"]
    assert [p.name for p in listed] == ["b.csv", "c.csv"]
    assert sorted(p.name for p in old.rglob("*.csv")) == ["b.csv", "c.csv"]
    assert (kept / "a.csv").exists()


def test_rolloff_rows_lists_safe_only_a_file_whose_every_row_the_store_holds(
    tmp_path: Path,
) -> None:
    tq.seeded(tmp_path, set())
    head = "symbol,day,open,high,low,close,volume\n"
    rows = [
        f"SPY,{d},{tq.bar(d).open},{tq.bar(d).high},{tq.bar(d).low},{tq.bar(d).close},1000\n"
        for d in tq.DAYS
    ]
    held, lacking = tmp_path / "held.csv", tmp_path / "lacking.csv"
    held.write_text(head + "".join(rows), "utf-8")
    lacking.write_text(head + rows[0] + "SPY,2026-11-30,1,2,0,1,5\n", "utf-8")
    safe, kept = quality_rolloff.rolloff_rows([held, lacking], tmp_path, [tq.SPY])
    assert (safe, kept) == ([held], [lacking])
    assert held.exists() and lacking.exists()


def test_a_weekly_bar_is_fresh_for_the_last_complete_week_and_stale_after_a_fortnight(
    tmp_path: Path,
) -> None:
    price, mondays = Decimal(600), (date(2026, 11, 2), date(2026, 11, 9), date(2026, 11, 16))
    for monday, why in zip(
        mondays, ("newest 2026-11-02, last session 2026-11-09", None, None), strict=True
    ):
        path = tmp_path / str(monday) / bars.LIVE
        at = datetime.combine(monday, time(), UTC)
        with bars.writing(path, bars.Source.IBKR) as held:
            held.timed(tq.SPY, "1wk", [Timed("1wk", at, price, price, price, price, 5)])
        assert quality.cell(path, tq.SPY, "1wk", tq.NOW) == why


def test_an_archive_refusing_for_six_hours_turns_the_monitor_red(tmp_path: Path) -> None:
    path = tq.seeded(tmp_path, set())
    state = tmp_path / "archive.json"
    for since, red in ((tq.NOW - timedelta(hours=7), True), (tq.NOW - timedelta(hours=1), False)):
        state.write_text(f'{{"refusing_since": "{since.isoformat()}"}}', "utf-8")
        said = quality.monitor(path, [tq.SPY], tq.refuse, tq.refuse, tq.NOW)
        assert ("the price archive has refused every ask since" in said) is red
