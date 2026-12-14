"""Contract: each kind is kept from a named free source once, or listed as missing."""

from pathlib import Path

import pytest

from desk import bars
from lab import longrun_kinds as kinds

HEAD = "Date,Mkt-RF,SMB,HML,RF\n"
TABLE = HEAD + "199007,-1.0,0,0,0.5\n199008,-9.0,0,0,0.5\n"


def test_each_kind_is_held_from_a_named_free_source_or_listed_as_missing(tmp_path: Path) -> None:
    store = tmp_path / "bars.db"
    assert kinds.keep(store, kinds.EX_US, TABLE) == 2
    held = bars.daily(store, kinds.FREE_KINDS[kinds.EX_US][0])
    assert [b.day.isoformat() for b in held] == ["1990-07-31", "1990-08-31"]
    assert held[0].close == 99.5  # 100 x (1 + (-1.0 + 0.5) / 100)
    assert kinds.keep(store, kinds.EX_US, TABLE) == 0  # a second run changes nothing
    with pytest.raises(ValueError, match=r"1990-09-01"):  # a missing month is refused by name
        kinds.keep(tmp_path / "o.db", kinds.EX_US, TABLE.replace("199008", "199009"))
    for kind in kinds.MISSING:  # a kind with no source is listed, never stood in for
        with pytest.raises(ValueError, match=kind):
            kinds.keep(tmp_path / "o.db", kind, TABLE)
