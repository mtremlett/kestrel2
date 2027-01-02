"""The morning's check asks each market for its own clean order test: a clean one in New York
never stands in for the one London missed, nor London's for New York's (TRD-15)."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import pytest
import test_command as tc

from desk import command

TUE = tc.MON + timedelta(days=1)


def _kept(root: Path, london: str, us: str) -> None:
    """Each market's one clean order test, of that day."""
    runs = root / "conformance"
    runs.mkdir(parents=True)
    for market, day in (("london", london), ("us", us)):
        (runs / f"trades-{market}-{day}-1505.csv").write_text("at,step\n", encoding="utf-8")


def _checked(
    root: Path, capsys: pytest.CaptureFixture[str], london: str, us: str
) -> tuple[int, str]:
    """Tuesday's check, as its command says it, with each market's one clean test of that day."""
    _kept(root, london, us)
    (root / "desk").mkdir()  #: the night's records, green, so the order tests alone are asked
    night = f"{TUE:%Y-%m-%d %H:%M} UTC"
    (root / "desk" / "deep.record").write_text(f"SIMCITY GREEN, {night}\n", encoding="utf-8")
    (root / "quality.record").write_text(f"ok at {TUE:%Y-%m-%dT%H:%M}Z\n", encoding="utf-8")
    env = {"KESTREL2_DATA": str(root)} | tc.KEYS
    failed = command.main(("--preflight",), env, lambda: TUE)
    return failed, capsys.readouterr().out


@pytest.mark.parametrize(
    ("london", "us", "missed"),
    [("20261113", "20261116", "London"), ("20261116", "20261113", "New York")],
)
def test_a_clean_order_test_in_one_market_never_hides_the_one_the_other_missed(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    london: str,
    us: str,
    missed: str,
) -> None:
    """Both markets traded on Monday. With a clean test of Monday's in each, Tuesday's check takes
    the order tests; with one market's last clean test Friday's, it refuses and names it."""
    tc._world(monkeypatch)
    wrong = f"{command.ORDER_TEST}: ValueError: "
    _, both = _checked(tmp_path / "both", capsys, "20261116", "20261116")
    assert f"{command.ORDER_TEST}: " in both and wrong not in both, both
    failed, line = _checked(tmp_path / "one", capsys, london, us)
    assert failed == 1 and wrong in line, f"{missed}'s missed order test was hidden: {line}"
    said = line.split(wrong)[1].split("; ")[0].split(". ")[0]
    assert missed in said and "Fri 13 Nov" in said, f"the market missed is not named: {said}"
    (other,) = {"London", "New York"} - {missed}
    assert other not in said, f"a market that did not miss is named: {said}"


def test_a_day_one_market_was_shut_asks_no_order_test_of_that_market(tmp_path: Path) -> None:
    """Thu 26 Nov is Thanksgiving: Friday takes New York's test of Wednesday, never London's."""
    fri = date(2026, 11, 27)
    _kept(tmp_path / "shut", "20261126", "20261125")
    assert "2 days old, of Wed 25 Nov in New York" in command._tested(tmp_path / "shut/desk", fri)
    _kept(tmp_path / "open", "20261125", "20261125")
    with pytest.raises(ValueError, match="^the newest .* none since Thu 26 Nov in London$"):
        command._tested(tmp_path / "open/desk", fri)
