"""The parts of each market's session no clean order test reached in seven days are named."""

from datetime import UTC, datetime
from pathlib import Path

from desk import conformance_tape as tape

NOW = datetime(2026, 12, 22, 22, 0, tzinfo=UTC)
CLEAN, FAILED = "6 steps done on VUSA, the account as found.", "3 steps done on VUSA, a buy FAILED."


def _ledger(root: Path, rows: list[tuple[int, int, int, str, str]]) -> str:
    text = "at,market,answer\n"
    for day, hh, mm, market, said in rows:
        at = datetime(2026, 12, day, hh, mm, tzinfo=UTC).isoformat()
        text += f'{at},{market},"CONFORMANCE {market}: {said}"\n'
    (root / tape.LEDGER).write_text(text, encoding="utf-8")
    return tape.told(root, NOW)


def test_the_hourly_line_names_each_part_of_the_session_no_clean_order_test_reached_this_week(
    tmp_path: Path,
) -> None:
    proven = [(21, 9, 30, "london", CLEAN), (21, 15, 0, "us", CLEAN), (21, 20, 30, "us", CLEAN)]
    #: a close older than seven days, and a middle not clean
    short = [(11, 16, 0, "london", CLEAN), (18, 12, 0, "london", FAILED), *proven]
    said = _ledger(tmp_path, short)
    assert "Not proven in 7 days: UK middle, UK close, US middle." in said.splitlines()
    #: 16:32 is London's closing auction, the close's own
    rest = [(22, 12, 0, "london", CLEAN), (22, 16, 32, "london", CLEAN), (22, 17, 30, "us", CLEAN)]
    assert "Not proven" not in _ledger(tmp_path, [*proven, *rest])
    every = "UK opening, UK middle, UK close, US opening, US middle, US close"
    assert f"Not proven in 7 days: {every}." in _ledger(tmp_path, []), "no run is not proven"
