import json
from datetime import date
from pathlib import Path

from desk import listing, quality_listed
from desk.lines import LINES


def test_a_london_line_with_no_kept_listing_is_named_and_one_kept_is_not(tmp_path: Path) -> None:
    """Each London line whose unit no kept broker listing gives is named; ISF, kept, is not; a
    dollar line, priced in one unit, never is."""
    kept = tmp_path / "desk" / listing.KEPT
    kept.mkdir(parents=True)
    row = {"contract": "1", "exchange": "LSEETF", "magnifier": 100, "steps": [["0", "0.01"]]}
    (kept / "2026-11-16.json").write_text(json.dumps({"ISF": row}), encoding="utf-8")
    london = {line.symbol for line in LINES if len(listing.UNITS[line.currency]) > 1}
    said = quality_listed.unlisted(tmp_path, LINES, date(2026, 11, 17))
    named = {line for line in london if any(w.startswith(f"{line}:") for w in said)}
    assert named == london - {"ISF"}
    assert all("no listing kept" in w for w in said)
    assert not any(w.startswith("SPY:") for w in said)


def test_a_london_line_whose_listing_only_the_history_job_kept_is_not_named_unlisted(
    tmp_path: Path,
) -> None:
    """A line's unit is known from the newest broker listing ANY job of the desk kept: ISF, kept
    only in the data folder's own listings (the history job's), is not named; VUSA, kept only by
    the trading desk, is not either; a London line kept in neither home still is."""
    row = {"contract": "1", "exchange": "LSEETF", "magnifier": 100, "steps": [["0", "0.01"]]}
    homes = ((tmp_path / listing.KEPT, "ISF"), (tmp_path / "desk" / listing.KEPT, "VUSA"))
    for home, symbol in homes:
        home.mkdir(parents=True)
        (home / "2026-12-21.json").write_text(json.dumps({symbol: row}), encoding="utf-8")
    london = {line.symbol for line in LINES if len(listing.UNITS[line.currency]) > 1}
    said = quality_listed.unlisted(tmp_path, LINES, date(2026, 12, 21))
    named = {line for line in london if any(w.startswith(f"{line}:") for w in said)}
    assert named == london - {"ISF", "VUSA"}


def test_the_hourly_table_counts_the_london_lines_no_kept_listing_gives_and_names_the_first(
    tmp_path: Path,
) -> None:
    """RB-450: a London line with no listing kept has no known unit; the table says so once."""
    from datetime import UTC, datetime
    from decimal import Decimal

    from desk import bars, quality
    from desk.lines import POLLED_LINES
    from desk.store import Bar

    lines = [line for line in POLLED_LINES if line.symbol in {"ISF", "SPY", "VUSA"}]
    paths = {name: tmp_path / name for name in (bars.HISTORY, bars.LIVE)}
    price = Decimal(100)
    with bars.writing(paths[bars.LIVE], bars.Source.IBKR) as held:
        for line in lines:
            held.days(line, [Bar(date(2026, 11, 16), price, price, price, price, 1000)])
    now = datetime(2026, 11, 17, tzinfo=UTC)
    kept = tmp_path / "desk" / listing.KEPT
    kept.mkdir(parents=True)
    row = {"contract": "1", "exchange": "LSEETF", "magnifier": 100, "steps": [["0", "0.01"]]}
    (kept / "2026-11-16.json").write_text(json.dumps({"ISF": row}), encoding="utf-8")
    rows = quality.table(paths, lines, now).splitlines()
    assert [r for r in rows if "no kept listing" in r] == ["no kept listing: 1, the first VUSA"]
    (kept / "2026-11-17.json").write_text(json.dumps({"VUSA": row}), encoding="utf-8")
    rows = quality.table(paths, lines, now).splitlines()
    assert [r for r in rows if "no kept listing" in r] == ["no kept listing: 0"]
