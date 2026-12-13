"""The monitor's roll-off: only what the store already holds is deleted or listed safe."""

from __future__ import annotations

from pathlib import Path

import test_quality as tq

from desk import quality_rolloff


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
