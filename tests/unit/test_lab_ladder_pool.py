"""Set EPON through its own door (`lab/ladder_set_epon.py`): what a second run judges again, the
family a line is judged among, and a market whose bars have gone stale."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest
from test_lab_ladder import (  # noqa: F401 - the fixture is used by name
    EDGE,
    ISF,
    NOISE,
    VUSA,
    _door,
    _rows,
    shares_once,
)
from test_lab_ladder import _set as _cells

from lab import folds, ladder, ladder_set_epon, tape, verdict

CLOCK = lambda: datetime(2026, 11, 14, tzinfo=UTC)  # noqa: E731


@pytest.mark.parametrize("eased", [True, False])
def test_a_pooled_cell_is_judged_among_its_rules_lines_eased_or_not(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, eased: bool
) -> None:
    monkeypatch.setattr(verdict, "EASED", eased)
    ladder.run(tmp_path, _door({VUSA: EDGE, ISF: NOISE}), {}, _cells(VUSA), CLOCK)
    (row,) = _rows(tmp_path)
    assert "error" not in row and "answer" in row
    assert "times 1 trials" in row["rungs"]["luck"][1], "its family, from the folder's registers"


def test_a_change_re_runs_only_its_own_specs_and_the_set_table_says_rungs_built(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    lines, rules = [VUSA, ISF], ["breakout_20_10", "williams_r"]
    book = _door({VUSA: EDGE, ISF: NOISE})
    door = ladder_set_epon.pooled(lambda: book)
    first = ladder_set_epon.epon(tmp_path, book, {}, lines, CLOCK, rules, door, records={})
    built, of = ladder.rungs_built()
    table = next((tmp_path / ladder.FOLDER / "sets").glob("*.md")).read_text("utf-8")
    assert f"rungs built: {built} of {of}\n" in table and of == 13
    assert "4 judged now, 0 kept from before" in first
    changed = tape.rule_code
    monkeypatch.setattr(tape, "rule_code", lambda s: "edited" if s == rules[1] else changed(s))
    again = ladder_set_epon.epon(tmp_path, book, {}, lines, CLOCK, rules, ladder.run, records={})
    assert "2 judged now, 2 kept from before" in again


def test_a_stale_market_publishes_a_named_gap_never_a_crash(tmp_path: Path) -> None:
    """ISF's bars end before VUSA's last sale: the pre-flight reads the market to the line's
    last bar (one window), so the set refuses to start naming ISF's first missing session;
    a market the keeper never held is named in the set's table (#2293)."""
    stale, rule = _door({VUSA: EDGE, ISF: NOISE[:-400]}), ["breakout_20_10"]
    with pytest.raises(folds.Gaps, match=f"first ISF has no bar on {NOISE[-400].day}"):
        ladder_set_epon.epon(tmp_path, stale, {}, [VUSA], CLOCK, rule, ladder.run)
    ladder_set_epon.epon(tmp_path / "no", _door({VUSA: EDGE}), {}, [VUSA], CLOCK, rule, ladder.run)
    table = next((tmp_path / "no" / ladder.FOLDER / "sets").glob("*.md")).read_text("utf-8")
    assert "ISF's bars end nowhere, none held" in table  #: a market the keeper refuses
