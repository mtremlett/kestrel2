"""What the paper broker's stop sales cost against the price each should have got (RB-794)."""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars, keeper, order_times
from desk.lines import LINES
from desk.spans import Five
from lab import cost_drift


def test_the_nightly_command_measures_each_stop_sale_against_its_level_or_a_lower_open(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A stop held overnight should get its level, or the open if that is lower; one bought the
    same day, its level. The dear ones are named, one with no saved price waits."""
    line = next(x for x in LINES if x.currency == "GBP")
    root = tmp_path / "desk"
    root.mkdir()
    cases = (  # strategy, nights held, the day's open (none: not saved), the price it sold at
        ("fair", 1, "102", "99.9"),
        ("gapped", 1, "98", "97.902"),
        ("dear", 1, "101", "98"),
        ("sameday", 0, "90", "97"),
        ("unsaved", 1, None, "50"),
        ("zoo_x", 1, "101", "100"),
    )
    ledger, stops = ["execution_id,order_id,symbol,quantity,price,day"], ["stop,level"]
    with bars.writing(tmp_path / keeper.HOT) as round_:
        for n, (name, nights, opened, price) in enumerate(cases):
            day = date(2026, 12, 1) + timedelta(days=2 * n)
            buy = f"20261201-{name}-{line.symbol}"
            bought = day - timedelta(days=nights)
            ledger.append(f"b{n},{buy},{line.symbol},10,105,{bought}")
            ledger.append(f"s{n},{buy}-stop,{line.symbol},-10,{price},{day}")
            stops.append(f"{buy}-stop,100")
            if opened is not None:
                at = datetime(day.year, day.month, day.day, 9, 0, tzinfo=UTC)
                first, later = Decimal(opened), Decimal(97)
                round_.five(
                    line,
                    [
                        Five(at, first, first, first, first, 1),
                        Five(at + timedelta(minutes=5), later, later, later, later, 1),
                    ],
                )
    (root / "ledger.csv").write_text("\n".join(ledger) + "\n", "utf-8")
    (root / "stops.csv").write_text("\n".join(stops) + "\n", "utf-8")
    monkeypatch.setattr(order_times, "first_fills", lambda _root: {})

    assert cost_drift.main({"KESTREL2_DATA": str(tmp_path)}) == 0
    said = capsys.readouterr().out.strip().splitlines()
    named = [s for s in said if s.startswith("stop sold dear:")]
    assert len(named) == 2, f"the two dear stop sales are not each named once: {said}"
    assert "20261201-dear-" in named[0] and "2.0000%" in named[0], named[0]
    assert "20261201-sameday-" in named[1] and "3.0000%" in named[1], named[1]
    (own,) = [s for s in said if s.startswith("stop sales, the desk's own:")]
    # 0.1, 0.1, 2 and 3 in the hundred: the gapped one is judged from its open of 98
    assert "4 measured" in own and "1 waiting" in own and "cost 1.3000%" in own, own
    (zoo,) = [s for s in said if s.startswith("stop sales, the machinery test's:")]
    assert "1 measured" in zoo and "0 waiting" in zoo and "cost 0.0000%" in zoo, zoo
    assert said[-1].startswith("cost drift"), "the drift is no longer the last word"
