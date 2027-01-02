"""Why a day did not count reaches his phone short, whole on the record (RB-705)."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path
from unittest.mock import Mock

import test_day_told_lost as lost

from desk import book, day, day_told, messenger


def test_a_lost_days_message_is_short_on_his_phone_and_whole_on_the_record(tmp_path: Path) -> None:
    """The 14th's halt of long words: his phone gets the day, the cause and the count of lost
    days, without the program's own error words; the record keeps every word."""
    root, sent = lost._root(tmp_path, lost.LOST[:-1]), list[str]()

    def post(words: str) -> int:
        sent.append(words)
        return len(sent)

    messenger.evening(root, lost.EVENING, lost.READY, Mock(side_effect=post))
    book._write(root / day.RECORDS, [day.HEADER, *map(day._row, lost.LOST)])
    told = messenger.lost(root, lost.EVENING + timedelta(minutes=43), post)
    assert told is not None and told.text == day_told.lost(root, lost.LOST[-1])
    assert "SIMCITY DIED" in told.text, "the record keeps it whole"
    phone = sent[-1]
    assert len(phone) < 200 and len(phone.splitlines()) <= 3, f"{len(phone)} characters: {phone}"
    assert "Error" not in phone and "NO-GO" not in phone, phone
    assert phone.startswith("❌ Why Mon 14 Dec did not count"), "it opens as it does today"
    assert day_told.HALT in phone and "5 of 7" in phone, phone
