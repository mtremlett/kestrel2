"""The plan's one reader: every module that reads docs/PLAN.md sees a card in a file of its own."""

import os
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import pytest

import check
from desk import book
from lab import plan_cards, promotion
from lab import progress as counted

BOOK = "## Phase 1\n\n### The data lane's book\n\n- [ ] **one** {id: data-one;}\n"
CARD = "- [x] **X** Scenes passing: **7 of 9**\n      {id: data-x; files: a.py}\n"
AT = datetime(2026, 12, 22, 12, tzinfo=UTC)


def _plant(root: Path, plan: str, cards: dict[str, str]) -> None:
    for path, text in {plan_cards.PLAN: plan, **cards}.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_bytes(text.encode())


def _commit(root: Path, day: str) -> None:
    who = ["-c", "user.name=t", "-c", "user.email=t@t", "-c", "core.autocrlf=false"]
    when = f"{day}T08:00:00+00:00"
    env = {"GIT_COMMITTER_DATE": when, "GIT_AUTHOR_DATE": when}
    for args in (["init", "-q", "-b", "main"], ["add", "docs"], [*who, "commit", "-qm", "plan"]):
        subprocess.run(  # noqa: S603 - fixed git arguments, no shell
            ["git", *args],  # noqa: S607
            cwd=root,
            timeout=120,
            check=True,
            env={**os.environ, **env},
        )


@pytest.fixture
def desk(tmp_path: Path) -> Path:
    """A scratch desk: yesterday's plan on main, and today's with card x in a file of its own."""
    _plant(tmp_path, BOOK, {})
    _commit(tmp_path, "2026-12-20")
    marked = BOOK + "<!-- cards: data -->\n"
    _plant(tmp_path, marked, {"docs/cards/data-lane/00001-data-x.md": CARD})
    _commit(tmp_path, "2026-12-22")
    return tmp_path


def test_a_card_file_under_a_lane_marker_is_read_as_a_box_of_that_lane(
    desk: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The four modules that read the plan, each asked for what it read: the progress count (from
    git), the published scenes, the plan's graduates and EPON's gate."""
    seen = counted.window(desk, "main", AT)
    assert dict(seen.ticked.lanes) == {"DATA": 1}, "the progress count misses the ticked card"

    def report(_: str, command: list[str]) -> None:
        Path(command[-1].partition("=")[2]).write_text("", encoding="utf-8")

    monkeypatch.setattr(check, "ROOT", desk)
    monkeypatch.setattr(check, "run", report)
    monkeypatch.setattr(check, "judge", lambda _: (7, 9, []))
    assert check.scenes([])[1] == 0, "the check misses the number the card publishes"

    read: list[str] = []

    def told(text: str, *_: object) -> tuple[str, ...]:
        read.append(text)
        return ()

    monkeypatch.setattr(promotion, "__file__", str(desk / "lab" / "promotion.py"))
    monkeypatch.setattr(promotion, "graduates", told)
    monkeypatch.setattr(book, "fills", lambda _: ())
    monkeypatch.setattr(book, "round_trips", lambda *_: ())
    promotion.main(["killed", str(desk)], {"KESTREL2_DATA": str(desk)})
    assert read == [BOOK + CARD], "the graduates' reader"


def test_with_no_card_file_the_plan_is_docs_plan_md_byte_for_byte() -> None:
    root = Path(__file__).resolve().parents[2]
    text = (root / "docs" / "PLAN.md").read_text(encoding="utf-8")
    assert plan_cards.render(BOOK, {}) == BOOK
    if not (root / plan_cards.CARDS).exists() and not plan_cards.MARKER.search(text):
        assert plan_cards.rendered(root) == text


def test_cards_stand_at_their_lanes_marker_by_number_then_id(desk: Path) -> None:
    marked = "a\n<!-- cards: data -->\nb\n<!-- cards: grid -->\n<!-- cards: money -->\nc\n"
    names = {"money 2-money-a": "m", "data 10-data-a": "z", "data 9-data-b": "y", "data 9-a": "x"}
    cards = {f"docs/cards/{n.replace(' ', '-lane/')}.md": f"{t}\n" for n, t in names.items()}
    assert plan_cards.render(marked, cards) == "a\nx\ny\nz\nb\nm\nc\n"
    assert plan_cards.rendered_at(desk, "main") == plan_cards.rendered(desk) == BOOK + CARD
    assert plan_cards.rendered_at(desk, "main~1") == BOOK


@pytest.mark.parametrize(
    ("plan", "path", "text"),
    [
        (BOOK, "docs/cards/data-lane/1-data-x.md", CARD),
        ("<!-- cards: data -->\n" * 2, "docs/cards/data-lane/1-data-x.md", CARD),
        ("<!-- cards: data -->\n", "docs/cards/data-lane/data-x.md", CARD),
        ("<!-- cards: data -->\n", "docs/cards/data-lane/1-data-x.md", CARD.rstrip()),
    ],
    ids=["no marker", "two markers", "no number", "no last newline"],
)
def test_a_card_with_no_one_place_in_the_plan_is_refused_by_name(
    plan: str, path: str, text: str
) -> None:
    with pytest.raises(ValueError, match=path):
        plan_cards.render(plan, {path: text})


def test_each_program_the_plan_progress_and_proof_tests_run_has_a_time_limit() -> None:
    """A program that never ends is ended and named, so it cannot hang a share (RB-1081)."""
    import ast

    bare = []
    for file in ("test_lab_plan_cards.py", "test_progress.py", "test_lab_proof_alone.py"):
        source = Path(__file__).with_name(file).read_text(encoding="utf-8")
        for call in (n for n in ast.walk(ast.parse(source)) if isinstance(n, ast.Call)):
            limited = "timeout" in {word.arg for word in call.keywords}
            if ast.unparse(call.func) == "subprocess.run" and not limited:
                bare.append(f"{file}: {ast.unparse(call.args[0])[:60]}")
    assert not bare, f"programs started with no time limit: {bare}"
