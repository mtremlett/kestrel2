"""Contract: French's monthly table is kept whole, a month at a time, once."""

from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars
from lab import longrun

HEAD = "Date,Mkt-RF,SMB,HML,RF\n"
TABLE = (
    HEAD
    + "192607,2.96,-2.56,-2.43,0.22\n192608,2.64,-1.17,3.82,0.25\n192609,0.36,-1.40,0.13,0.23\n"
)


def test_month_end_history_is_kept_whole_and_a_missing_month_is_refused_by_name(
    tmp_path: Path,
) -> None:
    store = tmp_path / "bars.db"
    assert longrun.keep(store, TABLE) == 6
    shares = bars.daily(store, longrun.FRENCH_SHARES)
    assert [b.day.isoformat() for b in shares] == [
        "1926-07-31",
        "1926-08-31",
        "1926-09-30",
    ]  # the day each is known
    assert shares[0].close == Decimal("103.1800")  # 100 x (1 + (2.96 + 0.22) / 100)
    assert bars.daily(store, longrun.FRENCH_CASH)[0].close == Decimal("100.2200")
    assert longrun.keep(store, TABLE) == 0  # a second run changes nothing
    for bad in (
        TABLE.replace("192608", "192609"),  # a repeated month
        TABLE.replace("192608,2.64,-1.17,3.82,0.25\n", ""),  # a missing one
        TABLE.replace("192607", "192608"),  # a late start
        TABLE.replace("2.64", "-99.99"),  # French's mark for no value
        TABLE.replace("2.64", ""),  # an unreadable cell
        TABLE.replace("0.25", "n/a"),
    ):
        with pytest.raises(ValueError, match=r"19\d\d-\d\d-01"):
            longrun.keep(tmp_path / "other.db", bad)
    with pytest.raises(ValueError, match="1926"):  # a short date names itself
        longrun.keep(tmp_path / "other.db", TABLE.replace("192607", "1926"))


ROOT = Path(__file__).resolve().parents[2]


def test_the_month_end_history_keeps_one_home_and_no_uncalled_kinds_module() -> None:
    """The month-end history lives in lab/longrun.py alone: the kinds module, called by
    nothing, is gone from the tree and from the data lane's manifest."""
    assert not (ROOT / "lab" / "longrun_kinds.py").exists()
    assert "lab/longrun_kinds.py" not in (ROOT / "manifest" / "data.toml").read_text("utf-8")
