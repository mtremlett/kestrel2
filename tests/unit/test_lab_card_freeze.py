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


def test_the_mark_covers_everything_a_daily_row_is_run_by() -> None:
    """A block or the spec book changed after the freeze would be another rule under one mark."""
    names = {path.name for path in card_freeze.ENGINE}
    assert names >= {"card_rows.py", "blocks.py", "block_cards.py", "block_stops.py", "spec.py"}
    assert names >= {"strategy.py", "card_board.py", "block_base.py", "search_sums.py"}
    assert all(path.exists() for path in card_freeze.ENGINE)


#: imported by the engine and no part of a rule: prices, the calendar, the ladder's own (its mark
#: is `judge_counted`'s) and the lists of funds
NO_RULE = {"lines", "store", "store_parts", "venues", "judge_book", "judge_strategies", "worlds"}
NO_RULE |= {"universe", "universe_parts", "bills", "card_freeze"}


def test_no_module_the_engine_imports_is_left_out_of_the_mark() -> None:
    """Read off the engine's own imports, so sums moved to another file are still under the mark."""
    named: set[str] = set()
    for path in card_freeze.ENGINE:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.ImportFrom) and node.module in ("desk", "lab"):
                named |= {alias.name for alias in node.names}
            elif isinstance(node, ast.ImportFrom) and str(node.module).startswith(
                ("desk.", "lab.")
            ):
                named.add(str(node.module).split(".")[1])
    assert named > {"strategy_parts", "block_cards"}
    assert named - NO_RULE <= {path.stem for path in card_freeze.ENGINE}
