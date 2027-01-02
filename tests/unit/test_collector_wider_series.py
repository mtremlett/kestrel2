"""The evening collection asks for the free series that listed strategies wait on."""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

from desk import collector

WANTED = (
    "CBBTCUSD RBAUBIS RBBRBIS RBCABIS RBCHBIS RBXMBIS RBGBBIS RBJPBIS RBMXBIS RBUSBIS"
    " IRLTLT01JPM156N DEXBZUS DEXMXUS IR3TIB01MXM156N"
).split()


def test_the_fourteen_waited_series_are_asked_whole_once_then_newest(tmp_path: Path) -> None:
    whole = [{"date": f"{1990 + n // 12}-{n % 12 + 1:02d}-01", "value": str(n)} for n in range(40)]
    asked: list[str] = []

    def ask(address: str) -> bytes:
        asked.append(address)
        rows = whole[-5:][::-1] if "limit=" in address else whole
        return json.dumps({"observations": rows}).encode()

    evening = datetime(2026, 12, 8, 22, 15, tzinfo=UTC)
    for when, newest in ((evening, False), (evening + timedelta(days=1), True)):
        asked.clear()
        assert collector.run(tmp_path, {"FRED_API_KEY": "hidden"}, when, ask) == 0
        got = {s: [a for a in asked if f"series_id={s}&" in a] for s in WANTED}
        assert {s: g for s, g in got.items() if len(g) != 1 or ("limit=" in g[0]) != newest} == {}
        kept = {s: len(collector.macro(tmp_path, s, when)) for s in WANTED}
        assert kept == dict.fromkeys(WANTED, 40)
