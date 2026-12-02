"""The two registries of eponymous rules cannot drift apart: the desk's files and the book."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from lab import ladder_epon, published, rulebook
from lab.published_epon import EPONYMOUS_PUBLISHED
from lab.rulebook import CATALOGUE


def _unserved(book: Iterable[str], specs: Path | None = None) -> list[str]:
    """Each published eponymous row with neither a desk/eponymous_*.py rule nor a catalogue spec."""
    return sorted(set(book) - set(rulebook.eponymous()) - set(rulebook.specs(specs)))


def test_every_eponymous_rule_is_published_and_every_publication_has_its_rule() -> None:
    files, book = ladder_epon.eponymous(), set(EPONYMOUS_PUBLISHED)
    unpublished = sorted(set(files) - book)
    assert not unpublished, f"in a desk/eponymous_*.py but not in the published book: {unpublished}"
    ruleless = _unserved(book)
    assert not ruleless, f"published eponymous, in no desk/eponymous_*.py nor spec: {ruleless}"
    both = sorted(book & set(published.PUBLISHED))
    assert not both, f"on file in both published books: {both}"


def test_a_published_row_served_by_a_spec_alone_has_its_rule_and_one_with_neither_is_named(
    tmp_path: Path,
) -> None:
    text = CATALOGUE.read_text("utf-8")
    one = text[
        text.index("[donchian_channel_breakout]") : text.index("[connors_three_day_high_low]")
    ]
    specs = tmp_path / "book.toml"
    specs.write_text(one.replace("donchian_channel_breakout", "planted_row"), "utf-8")
    assert "planted_row" not in rulebook.eponymous()
    assert _unserved({"planted_row", "no_rule_at_all"}, specs) == ["no_rule_at_all"]
