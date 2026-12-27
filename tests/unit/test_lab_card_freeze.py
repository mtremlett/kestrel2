"""Known answers for the freeze: a row not frozen, or changed since with its card or its engine, is
refused by name."""

import ast
import tomllib
from pathlib import Path

import pytest

from lab import card_freeze, card_rows


@pytest.fixture
def batch(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A made-up card, its row beside it, and a batch frozen with that one row in it."""
    (tmp_path / "trend").mkdir()
    card = tmp_path / "trend" / "g2344-card.md"
    card.write_text("hold gold while both rise\n", encoding="utf-8")
    raw = (card_rows.CARDS / "g2344.toml").read_text(encoding="utf-8").splitlines()
    named = [f'card = "trend/{card.name}"', f'card_sha256 = "{card_freeze.digest(card)}"']
    (tmp_path / "g2344.toml").write_text("\n".join(named + raw[2:]), encoding="utf-8")
    monkeypatch.setattr(card_freeze, "FROZEN_ROWS", tmp_path / "frozen.toml")
    monkeypatch.setattr(card_freeze, "CARDS", tmp_path)
    _freeze(tmp_path, f'g2344 = "{card_freeze.mark("g2344")}"\n')
    return tmp_path


def _freeze(folder: Path, line: str) -> None:
    """The frozen file holding one line, or none, the made-up card confirmed."""
    read = card_freeze.digest(folder / "trend" / "g2344-card.md")
    confirmed = f'[confirmed]\ng2344 = "{read}"\n'
    (folder / "frozen.toml").write_text(f"{confirmed}[rows]\n{line}", encoding="utf-8")


def _add(path: Path) -> None:
    """One more line at a file's end, which changes nothing it says."""
    path.write_text(path.read_text(encoding="utf-8") + "\n# one word more\n", encoding="utf-8")


def test_a_row_frozen_with_its_card_and_engine_unchanged_may_be_judged(batch: Path) -> None:
    """The one state in which there is no reason to refuse."""
    assert card_freeze.refusal("g2344", batch) is None


def test_a_row_not_frozen_or_not_written_is_never_judged(batch: Path) -> None:
    """Out of the batch is refused, and so is a name with no row."""
    _freeze(batch, "")
    assert "not frozen" in (card_freeze.refusal("g2344", batch) or "")
    assert "no row" in (card_freeze.refusal("g9999", batch) or "")


def test_a_row_changed_since_it_was_frozen_is_refused(batch: Path) -> None:
    """Even by a word that moves no number."""
    _add(batch / "g2344.toml")
    assert "changed since it was frozen" in (card_freeze.refusal("g2344", batch) or "")


def test_an_engine_changed_since_the_freeze_refuses_every_row(
    batch: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The rows say the same, and what reads them does not."""
    engine = batch / "engine.py"
    engine.write_text("", encoding="utf-8")
    monkeypatch.setattr(card_freeze, "ENGINE", (*card_freeze.ENGINE, engine))
    assert "changed since it was frozen" in (card_freeze.refusal("g2344", batch) or "")


def test_a_card_edited_or_gone_since_its_row_was_written_is_refused(batch: Path) -> None:
    """The row is a copy of the card as it was read: an edit makes the copy stale."""
    card = batch / "trend" / "g2344-card.md"
    _add(card)
    assert "card" in (card_freeze.refusal("g2344", batch) or "")
    card.unlink()
    assert "card" in (card_freeze.refusal("g2344", batch) or "")


def test_the_batch_on_file_names_only_rows_that_are_written() -> None:
    """The desk's own frozen file is readable and holds no name without a row."""
    frozen = tomllib.loads(card_freeze.FROZEN_ROWS.read_text(encoding="utf-8"))["rows"]
    assert set(frozen) <= set(card_rows.rows())


def test_no_row_of_the_batch_on_file_is_refused_as_the_code_stands() -> None:
    """RB-941: all 35 stood refused on 26 Dec, some since 25 Dec, and nothing said so."""
    frozen = tomllib.loads(card_freeze.FROZEN_ROWS.read_text(encoding="utf-8"))["rows"]
    assert frozen, "no row is frozen: nothing can be judged"
    whys = {name: card_freeze.refusal(name) for name in frozen}
    refused = [f"{n}: {why.removeprefix(f'{n}: ')}" for n, why in whys.items() if why]
    assert not refused, (
        f"{len(refused)} of {len(frozen)} frozen rows can no longer be judged:\n"
        + "\n".join(refused)
        + "\nLooking at no result, compare each row's holdings (lab.card_board.read, its `decided`)"
        " on the same bars, by the code it was frozen on and by this. The same: write its new"
        " lab.card_freeze.mark in lab/cards_frozen.toml with a dated note. Different: take it out"
        " of [rows] and name it in the note with its first differing session and the commit; put"
        " back later, it is a new try."
    )


def test_a_card_no_second_reader_confirmed_or_changed_since_they_did_is_never_judged(
    batch: Path,
) -> None:
    """Written and frozen is not enough: the card must be the very text found faithful."""
    frozen = (batch / "frozen.toml").read_text(encoding="utf-8")
    head, _, rows = frozen.partition("[rows]")
    (batch / "frozen.toml").write_text(f"[confirmed]\n[rows]{rows}", encoding="utf-8")
    assert "second reader" in (card_freeze.refusal("g2344") or "")
    other = head.replace(card_freeze.digest(batch / "trend" / "g2344-card.md"), "0" * 64)
    (batch / "frozen.toml").write_text(f"{other}[rows]{rows}", encoding="utf-8")
    assert "changed since" in (card_freeze.refusal("g2344") or "")


def test_a_rows_mark_holds_the_blocks_it_names_and_no_other() -> None:
    """A new block no row names moves no mark; a block a row names, and what it reads, moves its."""
    held = getattr(card_freeze, "held", None)
    assert held is not None, "card_freeze has no held(name): every mark still holds every block"
    gold = {path.name for path in held("g2344")}
    assert {"g2344.toml", "card_rows.py", "spec.py", "search_sums.py", "card_dates.py"} <= gold
    assert not gold & {"block_pnf.py", "block_box.py", "block_cards.py"}
    #: the engine makes a row's weeks and calm weights itself, so every mark holds both (RB-1025)
    assert {"block_weekly.py", "block_weights.py"} <= gold
    averages = {path.name for path in held("g72")}
    assert {"g72.toml", "block_cards.py", "block_base.py", "strategy.py", "spec.py"} <= averages
    assert not averages & {"block_pnf.py", "block_box.py"}
    assert {n for n in averages if n.startswith("block")} == {
        *(
            f"block_{part}.py"
            for part in ("base", "oscillators", "vwap", "weekly", "weights", "cards")
        ),
        "blocks.py",
    }
    for name in ("g2344", "g72"):
        files = held(name)
        assert files[0] == card_rows.CARDS / f"{name}.toml"
        #: every file whole, but of the book, which g72 reads, its own blocks' lines alone
        whole = card_freeze.mark(name) == card_freeze.digest(*files)
        assert whole == ("blocks.py" not in {path.name for path in files})


def test_a_block_set_up_in_the_book_holds_the_book_with_its_own_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Its parameters are written where its spot is: `lab/blocks.py`, though its class is not."""
    (tmp_path / "g1.toml").write_text('entry = "percent_b_under_run"\n', encoding="utf-8")
    monkeypatch.setattr(card_freeze, "CARDS", tmp_path)
    names = {path.name for path in card_freeze.held("g1")}
    assert {"block_bands.py", "blocks.py"} <= names
    assert not names & {"block_cards.py", "block_pnf.py"}


def _book_reads(monkeypatch: pytest.MonkeyPatch, *edits: tuple[str, str]) -> None:
    """The block book read as it would be with these words changed, the file itself untouched."""
    read = Path.read_text

    def edited(path: Path, encoding: str | None = None, errors: str | None = None) -> str:
        text = read(path, encoding, errors)
        for old, new in edits if path.name == "blocks.py" else ():
            assert text.count(old) == 1, old
            text = text.replace(old, new)
        return text

    monkeypatch.setattr(Path, "read_text", edited)


def _batch_on_file() -> list[str]:
    """The desk's own frozen rows, by id."""
    return list(tomllib.loads(card_freeze.FROZEN_ROWS.read_text(encoding="utf-8"))["rows"])


def test_a_block_added_to_the_list_leaves_every_frozen_mark_alone(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """RB-944: its import, class, range and line are all another block's, and stop no row."""
    marks = {name: card_freeze.mark(name) for name in _batch_on_file()}
    read = [n for n in marks if any(path.name == "blocks.py" for path in card_freeze.held(n))]
    assert len(read) > 1, "no frozen row reads the list: nothing is shown"
    _book_reads(
        monkeypatch,
        (
            "from lab.block_daily import",
            "import math\nfrom lab.block_new import Newer\nfrom lab.block_daily import",
        ),
        ("\nclass Always(Block):", "\nclass Newest(Always):\n    pass\n\n\nclass Always(Block):"),
        ("_AGO = Param(int, 1, 50)\n", "_AGO = Param(int, 1, 50)\n_NEW = Param(int, 2, 3)\n"),
        (
            '    "no_exit": Spot(',
            '    "newest": Spot(Kind.ENTRY, Newest, {"n": _NEW}),\n'
            '    "newer": Spot(Kind.EXIT, Newer, {}),\n    "no_exit": Spot(',
        ),
    )
    moved = [name for name, mark in marks.items() if card_freeze.mark(name) != mark]
    assert not moved, f"{len(moved)} of {len(marks)} marks moved by a block no row names"


#: a row, and a change to something the block it names is made of, however far down the book
CHANGED = {
    "its own line": ("T5-4b", "PercentBUnderRun, {", 'PercentBUnderRun, {"m": _AGO, '),
    "a range its line reads": ("T5-4b", "Param(int, 1, 49)", "Param(int, 1, 48)"),
    "where its class comes from": (
        "T5-4b",
        "    PercentBUnderRun,\n",
        "    X as PercentBUnderRun,\n",
    ),
    "its class": ("g1417", "self._test(bar.close, self._closes)\n\n\ndef", "False\n\n\ndef"),
    "a sum its line hands its class": ("g1417", "close <= closes.low()", "close < closes.low()"),
    "a class made by another name": ("T5-1b", "_above = partial(_Average, test=gt)", "_above = 1"),
    "a decorator on its class": ("T5-5b", "\nclass LowerRun(", "\n@final\nclass LowerRun("),
    "a line that belongs to no block": (
        "T5-5b",
        "_PCT = Param(int, 1, 50)",
        "LowerRun.see = Always.see\n_PCT = Param(int, 1, 50)",
    ),
}


@pytest.mark.parametrize("what", CHANGED)
def test_a_change_to_a_block_a_row_names_stops_that_row_until_compared(
    what: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The row is refused; g2344, which reads nothing of the book, is not."""
    row, old, new = CHANGED[what]
    kept = card_freeze.FROZEN_ROWS.read_text(encoding="utf-8").partition("[confirmed]")[2]
    marks = "\n".join(f'{name} = "{card_freeze.mark(name)}"' for name in (row, "g2344"))
    frozen = tmp_path / "frozen.toml"
    frozen.write_text(f"[rows]\n{marks}\n[confirmed]{kept}", encoding="utf-8")
    monkeypatch.setattr(card_freeze, "FROZEN_ROWS", frozen)
    assert card_freeze.refusal(row) is None
    _book_reads(monkeypatch, (old, new))
    assert "changed since it was frozen" in (card_freeze.refusal(row) or ""), what
    assert card_freeze.refusal("g2344") is None


def test_a_family_made_in_the_list_holds_its_line_there_and_the_file_that_makes_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The trend family's ranges are the book's, its table `lab/block_trend.py`'s, whoever wrote
    the class; a change to one family's line leaves the other's blocks alone."""
    (tmp_path / "g1.toml").write_text('exit = "close_under_ema_stop"\n', encoding="utf-8")
    (tmp_path / "g2.toml").write_text('entry = "lower_run"\n', encoding="utf-8")
    monkeypatch.setattr(card_freeze, "CARDS", tmp_path)
    assert {"block_bands.py", "block_trend.py"} <= {path.name for path in card_freeze.held("g1")}
    family, other = card_freeze.mark("g1"), card_freeze.mark("g2")
    _book_reads(monkeypatch, ("**_trend(DAYS_RANGE, _PCT)", "**_trend(DAYS_RANGE, _AGO)"))
    assert card_freeze.mark("g1") != family
    assert card_freeze.mark("g2") == other


#: imported by the engine and no part of a rule: prices, the calendar, the ladder's own (its mark
#: is `judge_counted`'s) and the lists of funds
NO_RULE = {"lines", "store", "store_parts", "venues", "judge_book", "judge_strategies", "worlds"}
NO_RULE |= {"universe", "universe_parts", "bills", "card_freeze"}


def test_no_module_a_row_is_run_by_is_left_out_of_its_mark() -> None:
    """Read off every row's own files' imports, so sums moved to another file stay under the mark;
    the block book's (`lab.blocks`) are its other blocks, held only by the rows that name them."""
    for name in card_rows.rows():
        files = card_freeze.held(name)
        named: set[str] = set()
        for path in (path for path in files if path.suffix == ".py" and path.name != "blocks.py"):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.ImportFrom) and node.module in ("desk", "lab"):
                    named |= {alias.name for alias in node.names}
                elif isinstance(node, ast.ImportFrom) and str(node.module).startswith(
                    ("desk.", "lab.")
                ):
                    named.add(str(node.module).split(".")[1])
        assert named - NO_RULE - {"blocks"} <= {path.stem for path in files}, name
        assert all(path.exists() for path in files)
