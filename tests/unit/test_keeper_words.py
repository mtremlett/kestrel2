"""The price keeper's word for a store not fresh is read without loading the keeper."""

import ast
from pathlib import Path


def test_the_keepers_stale_word_stands_in_a_file_that_loads_nothing_of_the_desk() -> None:
    """`Stale` and the one-day step: one object each, given from the keeper as before, so what
    catches one from the other's name still does; their home loads no desk or lab file."""
    from desk import keeper, keeper_words

    assert keeper.Stale is keeper_words.Stale
    assert keeper.DAY is keeper_words.DAY
    assert issubclass(keeper_words.Stale, LookupError)
    assert keeper_words.Stale("a", ()).missing == ()
    tree = ast.parse(Path(keeper_words.__file__).read_text(encoding="utf-8"))
    loads = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    loads |= {str(n.module) for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    assert not {one for one in loads if one.split(".")[0] in ("desk", "lab")}, loads
