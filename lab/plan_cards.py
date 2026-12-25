"""THE PLAN'S ONE READER (O546; his 22 Dec: "have cards always available"). `docs/PLAN.md` is one
file under one size ceiling, so its writers queue for it; a card may live in a file of its own
instead, `docs/cards/<lane>-lane/<seq>-<id>.md`, its box's lines verbatim, open or ticked.

`docs/PLAN.md` then holds one marker line per lane, `<!-- cards: data -->`. `render` puts the
lane's cards in the marker's place, by <seq> and then id, so a box moved to a file leaves the plan
its readers parse byte for byte as it was. With no card file and no marker the plan is the file.
Every reader of the plan reads it here (`test_no_module_reads_the_plan_but_through_render`).
"""

from __future__ import annotations

import re
import subprocess
from collections import defaultdict
from collections.abc import Mapping
from pathlib import Path

PLAN, CARDS = "docs/PLAN.md", "docs/cards"
CARD = re.compile(rf"{CARDS}/([a-z]+)-lane/(\d+)-([a-z0-9-]+)\.md")
MARKER = re.compile(r"^<!-- cards: ([a-z]+) -->\n", re.MULTILINE)


def render(index: str, cards: Mapping[str, str]) -> str:
    """The whole plan: PLAN.md's text with each lane's cards (path to text) at its marker. A card
    that cannot be placed exactly once is refused by name, never left out of the plan in silence."""
    lanes, books = MARKER.findall(index), defaultdict[str, list[tuple[int, str, str]]](list)
    for path, text in cards.items():
        card = CARD.fullmatch(path)
        if card is None or not text.endswith("\n") or lanes.count(card[1]) != 1:
            raise ValueError(
                f"{path} has no place in {PLAN}: a card is {CARDS}/<lane>-lane/<seq>-<id>.md, ends "
                "in a newline, and its lane has one line `<!-- cards: <lane> -->` in the plan"
            )
        books[card[1]].append((int(card[2]), card[3], text))
    return MARKER.sub(lambda lane: "".join(text for *_, text in sorted(books[lane[1]])), index)


def read_plan(plan: Path) -> str:
    """The whole plan from its PLAN.md, the card files read from the folder beside it."""
    home = plan.parent / "cards"
    files = {f"{CARDS}/{f.relative_to(home).as_posix()}": f for f in home.rglob("*") if f.is_file()}
    cards = {p: f.read_text(encoding="utf-8") for p, f in files.items()}  # bounded: a card, one box
    index = plan.read_text(encoding="utf-8")  # bounded: BUDGET.json's max_bytes_per_doc caps it
    return render(index, cards)


def rendered(root: Path) -> str:
    """The whole plan of a working tree."""
    return read_plan(root / PLAN)


def rendered_at(repo: Path, ref: str) -> str:
    """The whole plan at a git ref: one git call names its files, one reads them all."""
    named = git(repo, "ls-tree", "-r", "-z", "--name-only", "--full-tree", ref, "--", PLAN, CARDS)
    paths = named.decode().split("\0")[:-1]
    asked = "".join(f"{ref}:{path}\n" for path in paths)
    blobs, texts, at = git(repo, "cat-file", "--batch", asked=asked), dict[str, str](), 0
    for path in paths:  # each blob: `<sha> blob <size>`, its bytes, a newline
        start = blobs.index(b"\n", at) + 1
        at = start + int(blobs[at:start].split()[2])
        texts[path], at = blobs[start:at].decode().replace("\r\n", "\n"), at + 1
    if PLAN not in texts:
        raise ValueError(f"{ref} holds no {PLAN} in {repo}")
    return render(texts.pop(PLAN), texts)


def git(repo: Path, *args: str, asked: str = "") -> bytes:
    """What a git command prints, `asked` its input; a failed one raises."""
    return subprocess.run(  # noqa: S603 - fixed git arguments, no shell
        ["git", *args],  # noqa: S607
        cwd=repo,
        input=asked.encode(),
        capture_output=True,
        check=True,
    ).stdout
