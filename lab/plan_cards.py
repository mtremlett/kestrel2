"""THE PLAN'S ONE READER (O546; his 22 Dec: "have cards always available"). `docs/PLAN.md` is one
file under one size ceiling, so its writers queue for it; a card may live in a file of its own
instead, `docs/cards/<lane>-lane/<seq>-<id>.md`, its box's lines verbatim, open or ticked
(`-lane`: git ignores every folder named `data`, and that rule stays whole).

`docs/PLAN.md` then holds one marker line per lane, `<!-- cards: data -->`. `render` puts the
lane's cards in the marker's place, by <seq> and then id, so a box moved to a file leaves the plan
its readers parse byte for byte as it was. With no card file and no marker the plan is the file.
Every reader of the plan reads it here (`test_no_module_reads_the_plan_but_through_render`).

    python -m lab.plan_cards <lane> [<id> ...]    move the lane's finished boxes to files, the
                                                  ids named left where they are
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from collections import Counter, defaultdict
from collections.abc import Collection, Mapping
from pathlib import Path

PLAN, CARDS = "docs/PLAN.md", "docs/cards"
CARD = re.compile(rf"{CARDS}/([a-z]+)-lane/(\d+)-([a-z0-9-]+)\.md")
MARKER = re.compile(r"^<!-- cards: ([a-z]+) -->\n", re.MULTILINE)
BOX_LINE = re.compile(r"[ \t]*- \[[ x]\] ")
BOX_ID = re.compile(r"\{id:\s*([a-z0-9-]+)")


def render(index: str, cards: Mapping[str, str]) -> str:
    """The whole plan: PLAN.md's text with each lane's cards (path to text) at its marker. A stray
    is left out (`strays` names it, and the guard is red on it), so one never stops a reader."""
    books, lost = defaultdict[str, list[tuple[int, str, str]]](list), strays(index, cards)
    for path, text in cards.items():
        if (card := CARD.fullmatch(path)) and path not in lost:
            books[card[1]].append((int(card[2]), card[3], text))
    return MARKER.sub(lambda lane: "".join(text for *_, text in sorted(books[lane[1]])), index)


def strays(index: str, cards: Mapping[str, str]) -> list[str]:
    """The files of docs/cards with no one place in the plan: not named as a card, cut short of
    its last newline, or of a lane whose marker is not in the plan exactly once."""
    lanes = MARKER.findall(index)
    named = {path: card for path in cards if (card := CARD.fullmatch(path))}
    return sorted(
        path
        for path, text in cards.items()
        if path not in named or not text.endswith("\n") or lanes.count(named[path][1]) != 1
    )


def _whole(index: str, cards: Mapping[str, str]) -> str:
    """The rendered plan, each stray said by name where the reader's errors are read."""
    for path in strays(index, cards):
        sys.stderr.write(f"card check: {path} is no card of the plan, so it is left out of it\n")
    return render(index, cards)


def files(plan: Path) -> dict[str, str]:
    """The files of the cards folder beside a PLAN.md, by their path; one not named as a card is
    never opened, its text empty."""
    home, texts = plan.parent / "cards", dict[str, str]()
    for file in (f for f in home.rglob("*") if f.is_file()):
        path = f"{CARDS}/{file.relative_to(home).as_posix()}"
        card = CARD.fullmatch(path) is not None
        texts[path] = file.read_text(encoding="utf-8") if card else ""  # bounded: a card, one box
    return texts


def read_plan(plan: Path) -> str:
    """The whole plan from its PLAN.md, the card files read from the folder beside it."""
    index = plan.read_text(encoding="utf-8")  # bounded: BUDGET.json's max_bytes_per_doc caps it
    return _whole(index, files(plan))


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
        card = path == PLAN or CARD.fullmatch(path) is not None
        texts[path] = blobs[start:at].decode().replace("\r\n", "\n") if card else ""
        at += 1  # its newline
    if PLAN not in texts:
        raise ValueError(f"{ref} holds no {PLAN} in {repo}")
    return _whole(texts.pop(PLAN), texts)


def git(repo: Path, *args: str, asked: str = "") -> bytes:
    """What a git command prints, `asked` its input; a failed one raises."""
    return subprocess.run(  # noqa: S603 - fixed git arguments, no shell
        ["git", *args],  # noqa: S607
        cwd=repo,
        input=asked.encode(),
        capture_output=True,
        check=True,
    ).stdout


def pieces(plan: str) -> list[str]:
    """The plan cut whole: each box with its indented lines one piece, any other line its own."""
    cut: list[str] = []
    for line in plan.splitlines(keepends=True):
        if cut and line[:1] in (" ", "\t") and line.strip() and BOX_LINE.match(cut[-1]):
            cut[-1] += line
        else:
            cut.append(line)
    return cut


def move(
    index: str, lane: str, cards: Mapping[str, str], cap: int, leave: Collection[str] = ()
) -> tuple[str, dict[str, str]]:
    """PLAN.md's text without the lane's finished boxes, and each as a new card, in their order.
    A box stays that has no id or one in `leave`, holds an open part, or is over `cap` bytes.
    Refused whole unless the plan then read holds every piece it held, to the letter."""
    book = re.search(rf"^### The {lane} lane's book.*\n(?:(?!##).*\n)*", index, re.MULTILINE)
    if book is None:
        raise ValueError(f"{PLAN} has no book of the {lane} lane")
    mine = [int(card[2]) for path in cards if (card := CARD.fullmatch(path)) and card[1] == lane]
    kept, moved, marker = list[str](), dict[str, str](), f"<!-- cards: {lane} -->\n"
    for piece in pieces(book[0]):
        note = BOX_ID.search(piece)
        done = piece.startswith("- [x] ") and "- [ ] " not in piece and piece.endswith("\n")
        if not done or note is None or note[1] in leave or len(piece.encode()) > cap:
            kept.append(piece)
            continue
        if not moved and marker not in book[0]:
            kept.append(marker)
        number = max(mine, default=0) + len(moved) + 1
        moved[f"{CARDS}/{lane}-lane/{number:05}-{note[1]}.md"] = piece
    after = index[: book.start()] + "".join(kept) + index[book.end() :]
    was, now = render(index, cards), render(after, {**cards, **moved})
    if Counter(pieces(was)) != Counter(pieces(now)):
        raise ValueError(f"the {lane} lane's boxes would not all be read as they were: not moved")
    return after, moved


def main(argv: list[str]) -> int:
    """`python -m lab.plan_cards <lane> [<id> ...]` in a checkout: its finished boxes, moved."""
    if not argv:
        sys.exit("usage: python -m lab.plan_cards <lane> [<id to leave> ...]")
    plan, limits = Path(PLAN), Path("BUDGET.json")
    budget = json.loads(limits.read_text(encoding="utf-8"))  # bounded: one small file
    index = plan.read_text(encoding="utf-8")  # bounded: BUDGET.json's max_bytes_per_doc caps it
    after, moved = move(index, argv[0], files(plan), int(budget["max_bytes_per_card"]), argv[1:])
    for path, text in {**moved, PLAN: after}.items():
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_bytes(text.encode())
    sys.stdout.write(f"{len(moved)} finished boxes of the {argv[0]} lane moved to {CARDS}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
