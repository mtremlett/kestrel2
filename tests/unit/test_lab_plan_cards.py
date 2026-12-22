"""The plan's one reader: every module that reads docs/PLAN.md sees a card in a file of its own."""

import os
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import pytest

import check
from desk import book
from lab import ladder_preflight, ladder_set_epon, ladder_survivors, market, plan_cards, promotion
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
    monkeypatch.setattr(ladder_preflight, "_pool", list)
    monkeypatch.setattr(ladder_preflight, "refusals", told)
    monkeypatch.setattr(ladder_set_epon, "store", lambda _: (list, None, {}))
    monkeypatch.setattr(ladder_survivors, "survivors", lambda *_: ([], None))
    monkeypatch.setattr(market, "named", lambda _: {})
    ladder_preflight.main({"KESTREL2_DATA": str(desk)}, desk / plan_cards.PLAN)
    assert read == [BOOK + CARD] * 2, "the graduates' reader, then EPON's gate"


def test_with_no_card_file_the_plan_is_docs_plan_md_byte_for_byte() -> None:
    root = Path(__file__).resolve().parents[2]
    text = (root / "docs" / "PLAN.md").read_text(encoding="utf-8")
    assert plan_cards.render(BOOK, {}) == BOOK
    if not (root / plan_cards.CARDS).exists() and not plan_cards.MARKER.search(text):
        assert plan_cards.rendered(root) == text


def test_cards_stand_at_their_lanes_marker_by_number_then_id(desk: Path) -> None:
    marked = "a\n<!-- cards: data -->\nb\n<!-- cards: grid -->\n<!-- cards: money -->\nc\n"
    names = {"money-lane/2-money-a": "m", "data-lane/10-data-a": "z", "data-lane/9-data-b": "y"}
    names["data-lane/9-a"] = "x"
    cards = {f"docs/cards/{name}.md": f"{text}\n" for name, text in names.items()}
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
def test_a_stray_file_is_named_and_left_out_and_never_stops_a_reader(
    plan: str, path: str, text: str, desk: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert plan_cards.strays(plan, {path: text}) == [path]
    assert plan_cards.render(plan, {path: text}) == plan_cards.MARKER.sub("", plan)
    (desk / "docs/cards/Thumbs.db").write_bytes(b"\xff\xfe")
    assert plan_cards.rendered(desk) == BOOK + CARD
    assert "docs/cards/Thumbs.db" in capsys.readouterr().err


def test_a_lanes_finished_boxes_move_to_files_and_nothing_is_lost(
    desk: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    done = "- [x] **{0}**\n      {{id: {0}; files: a.py}}\n  - [x] a part\n"
    first, second, big = (done.format(name) for name in ("data-a", "data-b", "data-" + "c" * 200))
    stay = ["- [ ] **open** {id: data-o;}\n", "- [x] no id\n", big, "\n", "prose\n"]
    stay.append("- [x] half {id: data-h;}\n  - [ ] open part\n")
    other = "\n### The grid lane's book\n\n- [x] {id: grid-a;}\n"
    plan = "### The data lane's book\n\n" + first + "".join(stay) + second + other
    after, moved = plan_cards.move(plan, "data", {}, 200)
    folder = "docs/cards/data-lane/"
    assert moved == {folder + "00001-data-a.md": first, folder + "00002-data-b.md": second}
    marker = "<!-- cards: data -->\n"
    assert after == "### The data lane's book\n\n" + marker + "".join(stay) + other
    again, more = plan_cards.move(after.replace(stay[0], done.format("data-o")), "data", moved, 200)
    assert list(more) == [folder + "00003-data-o.md"] and again.count(marker) == 1
    assert list(plan_cards.move(plan, "data", {}, 200, ["data-a"])[1].values()) == [second]
    assert counted.ticked(plan, plan_cards.render(after, moved)).total == 0, "a move is no tick"
    with pytest.raises(ValueError, match="not moved"):  # a line that would join the box above it
        plan_cards.move(plan.replace("prose\n", marker + "      loose\n"), "data", {}, 200)

    (desk / "BUDGET.json").write_text('{"max_bytes_per_card": 200}', encoding="utf-8")
    _plant(desk, plan, {})
    (desk / "docs/cards/data-lane/00001-data-x.md").unlink()
    monkeypatch.chdir(desk)
    assert plan_cards.main(["data"]) == 0
    assert plan_cards.rendered(desk) == plan_cards.render(after, moved)
