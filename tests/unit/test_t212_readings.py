"""What is told and remembered of RSI and CCI has one home, desk.t212_readings."""

from __future__ import annotations

from datetime import time
from pathlib import Path

import pytest
from test_t212_watch import ISIN, Phone, _client

from desk import t212_readings, t212_watch


def test_a_look_sends_and_remembers_the_readings_its_one_home_gives(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The home's at_look gives what to remember and what to send, each by its key."""
    kept, told = (
        {f"{ISIN} 1h CCI oversold": "remembered"},
        {"readings 1": ("planted", (f"{ISIN} 1h RSI oversold",))},
    )
    monkeypatch.setattr(t212_readings, "at_look", lambda *_a: (kept, told))
    phone = Phone(tmp_path)
    assert phone.look(_client(100, 100), time(10)).count("planted") == 1
    remembered = (tmp_path / "last.csv").read_text(encoding="utf-8")
    assert "1h CCI oversold" in remembered
    assert "1h RSI oversold" not in remembered, "the watch remembers only what the home says to"
    assert not {"rsi_of", "cci_of", "zones", "crossings"} & set(vars(t212_watch))
