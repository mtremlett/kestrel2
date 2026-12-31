"""No fund identifier enters this public repository outside the instrument master (RB-608): a
checksum-valid ISIN in tracked text is one `desk/lines.py` holds, or a made-up one under the
prefix ZZ, which no market issues."""

from __future__ import annotations

import re
import subprocess
from collections.abc import Mapping
from pathlib import Path

from desk.lines import valid_isin

ROOT = Path(__file__).resolve().parents[2]
MASTER = "desk/lines.py"
MADE_UP = "ZZ"
UNDER = ("docs/", "desk/", "lab/", "tests/", "manifest/")
SHAPE = re.compile(r"\b[A-Z]{2}[A-Z0-9]{9}[0-9]\b")


def _identifiers(text: str) -> set[str]:
    return {word for word in SHAPE.findall(text) if valid_isin(word)}


def _tracked() -> dict[str, str]:
    """The text of every tracked file the rule reads; a file that is not UTF-8 is no text."""
    names = subprocess.run(  # noqa: S603
        ["git", "ls-files", "-z"],  # noqa: S607
        cwd=ROOT,
        capture_output=True,
        check=True,
    ).stdout.decode()
    texts = {}
    for name in names.split("\0"):
        if name.startswith(UNDER) or ("/" not in name and name.endswith(".md")):
            raw = (ROOT / name).read_bytes()
            if b"\0" not in raw:
                texts[name] = raw.decode("utf-8", errors="replace")
    return texts


def _strays(texts: Mapping[str, str]) -> list[str]:
    """The files naming an identifier the master does not hold, never the identifier itself."""
    held = _identifiers(texts[MASTER])
    return sorted(
        name
        for name, text in texts.items()
        if any(not word.startswith(MADE_UP) for word in _identifiers(text) - held)
    )


def test_no_identifier_outside_the_instrument_master() -> None:
    assert _strays(_tracked()) == []


def test_a_planted_identifier_the_master_does_not_hold_is_named() -> None:
    body = "Q" + "Z" + "0" * 9  #: a user-assigned prefix, assembled so this file holds none
    (word,) = (body + str(d) for d in range(10) if valid_isin(body + str(d)))
    texts = {MASTER: "", "docs/x.md": f"bought {word} today", "README.md": "ZZ tickers"}
    assert _strays(texts) == ["docs/x.md"]
    assert _strays({**texts, MASTER: f'isin="{word}"'}) == []
