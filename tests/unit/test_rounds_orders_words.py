"""rounds: a round's orders message says a refusal many orders met once, with its lines."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import pytest
from test_rehearse_stalls import scripted
from test_running import DIP, ID, MON, _desk

from desk import book, rehearse, rounds, running_notes
from desk.halt import Blocker

STALE = "not sent, its newest answer is not the one its ticket was made on"
DOWN = "the broker did not take it"


def _refused(rule: str, line: str, why: str, by: Blocker = Blocker.GATE) -> book.Sent:
    name = f"20261113-{rule}-{line}"
    return book.Sent(name, 0, f"{name}: {why}", by)


def test_a_refusal_many_orders_of_a_round_met_is_told_once_with_its_lines(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """29 Dec 2026: London's orders message was 3,580 characters, on 21 Dec 30,647: one reason,
    word for word, for order after order. An order the broker had is told whole, as before."""
    lines = [f"LN{n:02}" for n in range(30)]
    many = [_refused("inc_board raschke_swing", line, STALE) for line in lines]
    two = [
        _refused("breakout_20_10", line, f"{line} is correlated 0.9{n} with held IITU, above 0.90")
        for n, line in ((5, "VUSA"), (6, "VUAG"))
    ]
    alone = _refused("supertrend_10_3", "ISF", "ISF closed under its 200-day average")
    had = [_refused("breakout_20_10", line, DOWN, Blocker.BROKER) for line in ("CSP1", "EQQQ")]
    trade = rounds._trade
    monkeypatch.setattr(
        rounds, "_trade", lambda *a, **k: (*trade(*a, **k), *many, *two, alone, *had)
    )
    scripted(monkeypatch, accepts=ID, fills=False)
    desk, _ = _desk(tmp_path, IITU=DIP, AAPL=DIP, SMGB=DIP)
    lived = rehearse.lived(desk, MON, MON + timedelta(minutes=5))
    (words,) = [w for w in lived.told if w.startswith("London, today's orders: ")]
    assert f"{ID}, 0 shares done" in words and "Submitted" in words, "the order that went is lost"
    assert "ISF closed under its 200-day average" in words, "a reason met once is lost"
    assert all(line in words for line in (*lines, "VUSA", "VUAG")), "a refused line is not named"
    assert words.count("its newest answer is not the one") == 1, "one reason, told order by order"
    assert words.count("is correlated") == 1, "one limit, told for each line it stopped"
    assert words.count(DOWN) == 2, "an order the broker had is said by itself"
    assert "30 " in words, "how many orders the reason stopped is not told"
    assert len(words) < 1000, f"{len(words)} characters"
    record = " ".join(note.words for note in running_notes.notes(desk.root))
    assert all(f"{s.order_id}, 0 shares done ({s.reason})" in record for s in (*many, *two))
    assert record.count(" shares done") == 36, "the rehearsal's count of the day's orders moved"
    assert not any("refused orders in full" in w for w in lived.told), "the record was told"
