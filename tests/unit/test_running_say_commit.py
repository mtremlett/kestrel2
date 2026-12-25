"""The commit a day trades on: kept on the desk's own record, never told to him as a bare code."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import Mock

from desk import messenger, running_say
from desk.running_notes import _note, notes

HEAD = "19872b99847acb7e77088dac5a2aae64090aef74"  #: the commit 24 Dec traded on
BARE = re.compile(r"\b[0-9a-f]{40}\b")  #: a commit code, as his phone showed it


def test_the_commit_a_day_trades_on_is_kept_on_the_record_and_never_told_to_him_as_a_bare_code(
    tmp_path: Path,
) -> None:
    morning = datetime(2026, 12, 24, 8, 1, tzinfo=UTC)
    _note(tmp_path, morning.replace(hour=7, minute=15), "traded on commit", HEAD)
    running_say._owed(tmp_path, morning, {}, Mock(), notes(tmp_path))
    assert [n.words for n in notes(tmp_path) if n.what == "traded on commit"] == [HEAD]
    told = [asked.text for asked in messenger.waiting(tmp_path)]
    assert told, "the desk still tells him what he is owed"
    assert not [text for text in told if BARE.search(text)], told
