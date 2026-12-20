"""ONE FILE PER OPEN CARD (O546, his Sat 19 Dec: "we keep having the issue of not enough cards ...
fix this at root"; step H of the card-supply root fix). Every open box with an id lives in
docs/cards/<lane>/<id>.md and docs/PLAN.md holds, in its place, one index line naming it, so card
pull requests of different lanes never edit one card. These guards hold the index to the cards
exactly: an index line with no card, a card no index line names, a card in another lane's folder
or not open, or a tree `python -m lab.plan_cards sync` would change, is red."""

from __future__ import annotations

import tomllib
from pathlib import Path

from lab import plan_cards
from lab.plan_cards import CARD_ID, CARD_LINE

ROOT = Path(__file__).resolve().parents[2]


def test_the_plans_index_names_each_card_once_and_every_card_is_named() -> None:
    index = (ROOT / plan_cards.PLAN).read_text(encoding="utf-8")
    named = [f"docs/cards/{m[2]}/{m[1]}.md" for m in CARD_LINE.finditer(index)]
    assert len(named) == len(set(named)), f"an index line twice: {named}"
    missing = [p for p in named if not (ROOT / p).is_file()]
    assert not missing, f"index lines of docs/PLAN.md with no card: {missing}"
    assert not plan_cards.orphans(ROOT), f"cards no index line names: {plan_cards.orphans(ROOT)}"


def test_each_card_is_one_open_box_of_its_own_lane_named_by_its_file() -> None:
    lanes = set(tomllib.loads((ROOT / "manifest.toml").read_text("utf-8"))["lanes"]) | {"runner"}
    wrong = []
    for path in sorted((ROOT / plan_cards.CARDS).rglob("*.md")):
        text, card = path.read_text(encoding="utf-8"), path.stem
        ids = CARD_ID.findall(text)
        if (
            not text.startswith("- [ ] ")
            or ids != [card]
            or text.count("\n- [")
            or path.parent.name != plan_cards.lane(card)
            or path.parent.name not in lanes
        ):
            wrong.append(path.relative_to(ROOT).as_posix())
    assert (
        not wrong
    ), f"cards that are not one open box of their own lane, id as the file's name: {wrong}"


def test_the_plan_and_its_cards_are_what_sync_writes() -> None:
    """A hand edit that leaves an open box inline, a ticked card still in docs/cards, or a card
    whose text differs from what the plan renders, is red: run `python -m lab.plan_cards sync`."""
    assert plan_cards.sync(ROOT, write=False) == [], "run `python -m lab.plan_cards sync`"


def test_the_rendered_plan_round_trips(tmp_path: Path) -> None:
    """render(split(text)) is the text, byte for byte, on today's plan and a planted one."""
    full = plan_cards.rendered(ROOT)
    for text in (full, "# p\n\n- [ ] **a**\n      {id: money-a; outcome: fl}\n- [x] b\n- [ ] c\n"):
        index, cards = plan_cards.split(text)
        assert plan_cards.render(index, cards.__getitem__) == text
        assert plan_cards.split(plan_cards.render(index, cards.__getitem__)) == (index, cards)
    (tmp_path / "docs").mkdir()
    planted = "- [ ] **a**\n      {id: money-a; outcome: fl}\n- [ ] **b**\n      {id: data-b; x}\n"
    (tmp_path / plan_cards.PLAN).write_bytes(planted.encode())
    assert len(plan_cards.sync(tmp_path)) == 3 and plan_cards.sync(tmp_path) == []
    card = tmp_path / "docs/cards/money/money-a.md"
    card.write_bytes(card.read_bytes().replace(b"- [ ]", b"- [x]"))
    assert plan_cards.sync(tmp_path) == ["docs/PLAN.md", "docs/cards/money/money-a.md"]
    assert not card.exists() and plan_cards.rendered(tmp_path).startswith("- [x] **a**\n")
