"""A fill that arrives after the day's clean check has the account checked again."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock

import pytest
from test_reports import END
from test_running import ID, MADE, MON, RATES, _desk, _step

from desk import book, clearance
from desk.broker import Fill
from desk.clearance import Check
from desk.running_notes import _note


def test_a_further_fill_after_the_clean_check_has_the_account_checked_again(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    desk, _ = _desk(tmp_path)
    first = Fill("0000e859.6553f2a0.01.01", ID, "IITU", 10, Decimal("37.55"), MON.date())
    book.record_rates(tmp_path, MON.date(), RATES)
    book._record(tmp_path, [first])
    clearance._keep(tmp_path, (Check(MON, ()),))
    _note(tmp_path, MON, "orders LSE", "London's round is done.")
    clean = Check(MON, ())
    check = Mock(side_effect=[ValueError("the account was not read"), clean])
    monkeypatch.setattr(clearance, "check", check)
    _step(monkeypatch, desk, MON + timedelta(minutes=5), [END])
    assert not check.called, "nothing new was learnt, yet the account was checked again"
    with pytest.raises(ValueError, match="not read"):
        _step(monkeypatch, desk, MON + timedelta(minutes=10), [MADE, END])
    assert sum(f.quantity for f in book.fills(tmp_path)) == 36, "the further fill was not taken in"
    _step(monkeypatch, desk, MON + timedelta(minutes=15), [END])
    assert check.call_count == 2, "the check of the new shares failed and was not tried again"
    _step(monkeypatch, desk, MON + timedelta(minutes=20), [END])
    assert check.call_count == 2, "the new shares were checked, yet checked again"
