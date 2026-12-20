"""ONE FILE PER OPEN CARD (O546, his 19 Dec: card PRs of different lanes never touch one card).

Each open box of the plan that names an id lives in `docs/cards/<lane>/<id>.md`, its lines verbatim;
`docs/PLAN.md` keeps, in the box's place, one index line `- [ ] [<id>](cards/<lane>/<id>.md)`, and
everything else (ticked boxes, prose, an open box with no id) inline. `render` puts the cards back
in their places: the plan every reader reads, byte for byte the one file it was. `split` is its
inverse, and `sync` (render, then split, written back) is the one writer: the migration, a tick
(the card's `[x]` inlined, its file gone) and a new card (its file and index line) alike.

    python -m lab.plan_cards sync    write PLAN.md and docs/cards from what they render
    python -m lab.plan_cards check   exit 1 when sync would change anything
"""

from __future__ import annotations

import re
import sys
from collections.abc import Callable
from pathlib import Path

PLAN, CARDS = "docs/PLAN.md", "docs/cards"
CARD_LINE = re.compile(r"^- \[ \] \[([a-z0-9-]+)\]\(cards/([a-z]+)/\1\.md\)\n", re.MULTILINE)
CARD_ID = re.compile(r"\{id: ([a-z0-9-]+);")


def lane(card: str) -> str:
    """A card's lane: its id's first word (money-..., rungs-...)."""
    return card.split("-", 1)[0]


def index_line(card: str) -> str:
    """The one line of docs/PLAN.md that stands in an open card's place."""
    return f"- [ ] [{card}](cards/{lane(card)}/{card}.md)\n"


def render(index: str, read: Callable[[str], str]) -> str:
    """The whole plan: each index line replaced by its card (`read` takes cards/<lane>/<id>.md)."""
    return CARD_LINE.sub(lambda m: read(f"cards/{m[2]}/{m[1]}.md"), index)


def blocks(text: str) -> list[str]:
    """The plan cut into pieces, each open box (its `- [ ] ` line and indented lines) one piece."""
    pieces: list[str] = []
    for line in text.splitlines(keepends=True):
        if pieces and line[:1] in (" ", "\t") and pieces[-1].startswith("- [ ] "):
            pieces[-1] += line
        else:
            pieces.append(line)
    return pieces


def split(text: str) -> tuple[str, dict[str, str]]:
    """PLAN.md's own text, and each open box with an id as `cards/<lane>/<id>.md` -> its text."""
    index, cards = [], {}
    for piece in blocks(text):
        found = CARD_ID.search(piece) if piece.startswith("- [ ] ") else None
        if found is None or CARD_LINE.fullmatch(piece) or not piece.endswith("\n"):
            index.append(piece)
            continue
        card = found[1]
        cards[f"cards/{lane(card)}/{card}.md"] = piece
        index.append(index_line(card))
    return "".join(index), cards


def _read(path: Path) -> str:
    with path.open(encoding="utf-8", newline="") as f:
        return f.read()  # bounded: the plan under its byte ceiling, or one card of it


def read_plan(plan: Path) -> str:
    """The whole plan from a PLAN.md file, its cards read beside it (none: the file as it is)."""
    return render(_read(plan), lambda p: _read(plan.parent / p))


def rendered(root: Path) -> str:
    """The whole plan of a working tree."""
    return read_plan(root / PLAN)


def rendered_at(repo: Path, ref: str) -> str:
    """The whole plan at a git ref, read from git alone."""

    from lab.progress import _git  # the one git reader of the plan; it imports this module

    return render(
        _git(repo, "show", f"{ref}:{PLAN}"), lambda p: _git(repo, "show", f"{ref}:docs/{p}")
    )


def sync(root: Path, write: bool = True) -> list[str]:
    """The paths sync changes (written when `write`): PLAN.md, new or changed cards, and the cards
    its index named that are no longer open (ticked, inlined). A card no index line names is never
    deleted: `orphans` names it, and the guard refuses it."""
    index, cards = split(rendered(root))
    want = {PLAN: index, **{f"docs/{p}": t for p, t in cards.items()}}
    named = {f"docs/cards/{m[2]}/{m[1]}.md" for m in CARD_LINE.finditer(_read(root / PLAN))}
    changed = [p for p, t in want.items() if not (root / p).is_file() or _read(root / p) != t]
    gone = sorted(named - set(want))
    for path in changed if write else []:
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_bytes(want[path].encode("utf-8"))
    for path in gone if write else []:
        (root / path).unlink()
    return changed + gone


def orphans(root: Path) -> list[str]:
    """Card files no index line of PLAN.md names."""
    named = {f"docs/cards/{m[2]}/{m[1]}.md" for m in CARD_LINE.finditer(_read(root / PLAN))}
    have = {p.relative_to(root).as_posix() for p in (root / CARDS).rglob("*")} - {CARDS}
    return sorted(p for p in have - named if not (root / p).is_dir())


def main(argv: list[str]) -> int:
    """`python -m lab.plan_cards sync|check`: 1 on a stray card, or on check when sync writes."""
    if argv[1:] not in (["sync"], ["check"]):
        sys.exit("usage: python -m lab.plan_cards sync|check")
    paths = sync(Path.cwd(), write=argv[1] == "sync")
    stray = orphans(Path.cwd())
    said = [*paths, *(f"{p}: no index line names it" for p in stray)]
    sys.stdout.write("\n".join(said or ["PLAN.md and docs/cards agree"]) + "\n")
    return int(bool(stray) or (argv[1] == "check" and bool(paths)))


if __name__ == "__main__":
    sys.exit(main(sys.argv))
