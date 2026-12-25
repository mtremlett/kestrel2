"""His phone is told plain words, never the desk's raw ids (his 23 Dec)."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from pathlib import Path

from desk import messenger


def test_a_message_naming_a_commit_a_row_and_a_pull_request_reaches_his_phone_without_them(
    tmp_path: Path,
) -> None:
    posted: list[str] = []

    def post(words: str) -> int:
        posted.append(words)
        return 1

    words = "London stop moved for VUSA on commit 21ce1602, row RB-705, pull request #7002"
    now = datetime(2026, 12, 23, 9, 0, tzinfo=UTC)
    sent = messenger.send(tmp_path, now, "stop 2026-12-23", words, post)
    (said,) = posted
    assert not re.search(r"\b[0-9a-f]{7,40}\b", said), said
    assert "RB-" not in said and not re.search(r"#\d", said), said
    assert "London stop moved for VUSA" in said, said
    assert sent.text == words
    assert messenger.plain("sold 1234567 shares, stop 4.20") == "sold 1234567 shares, stop 4.20"
