"""Old "not held" notes read again against the series kept now (RB-857)."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars as database
from desk import venues
from desk.lines import TAG, Line
from desk.store import Bar
from lab import universe

HEAD = ("order", "id", "class", "what it needs", "note")
LACKS = "no dividend-adjusted bars for {}; every other part is there"
ROWS = (
    ("1", "g1", "RUNS TODAY", "", "read by hand"),
    ("2", "g2", "DATA", LACKS.format("XLB XLE"), "a"),
    ("3", "g3", "DATA", LACKS.format("UUP FXE"), "b"),
    ("4", "g4", "DATA", "VIX index", "c"),
    ("5", "g5", "DATA", "VIX and minute bars", "d"),
    ("6", "g6", "DATA", "single shares, the dead ones too", "e"),
    ("7", "g7", "ONE BLOCK", "month_end", "f"),
)


def test_a_page_whose_series_is_now_kept_stops_waiting_and_a_half_landed_one_does_not(
    tmp_path: Path,
) -> None:
    days = venues.sessions("US", date(2026, 11, 2), date(2026, 11, 2) + timedelta(8))
    price = Decimal(20)
    held = [Bar(d, price, price, price, price, 0) for d in days]
    with database.writing(tmp_path / database.LIVE) as opened:
        for symbol in (f"XLB{TAG}", f"XLE{TAG}", f"UUP{TAG}", "^VIX"):  #: FXE has not landed
            opened.daily(Line(symbol, "US", "USD", 1), held)
    old, new = tmp_path / "list.tsv", tmp_path / "again.tsv"
    text = "\n".join("\t".join(row) for row in (HEAD, *ROWS)) + "\n"
    old.write_text(text, encoding="utf-8")

    said = universe.landed(tmp_path, old, new)

    head, *rows = (ln.split("\t") for ln in new.read_text(encoding="utf-8").splitlines())
    assert tuple(head) == HEAD and [r[1] for r in rows] == [r[1] for r in ROWS]
    by = {r[1]: r for r in rows}
    assert by["g2"][2:4] == ["RUNS TODAY", ""], "both its funds are held and nothing else lacked"
    #: the series is there but nobody has read the rest of the page: it asks to be read again
    assert by["g4"][2] == "UNSURE" and "^VIX" in by["g4"][3] and str(days[0]) in by["g4"][3]
    for same in ("g1", "g3", "g5", "g6", "g7"):
        assert tuple(by[same]) == next(r for r in ROWS if r[1] == same), f"{same} was changed"
    assert old.read_text(encoding="utf-8") == text, "the list it read is never written over"
    assert "5 pages waited for data, 3 still wait" in said and "g2" in said and "g4" in said
    with pytest.raises(ValueError, match="never written over"):
        universe.landed(tmp_path, old, old)
