"""The block registry's shape: a block that only fixes its parent's setting is a registry entry."""

import ast
from pathlib import Path

import lab.blocks


def _only_fixes_its_parents_setting(node: ast.ClassDef) -> bool:
    """Whether the class is a docstring and an `__init__` whose one statement calls super's."""
    match [
        s for s in node.body if not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant))
    ]:
        case [
            ast.FunctionDef(
                name="__init__",
                body=[
                    ast.Expr(
                        value=ast.Call(
                            func=ast.Attribute(value=ast.Call(func=ast.Name(id="super")))
                        )
                    )
                ],
            )
        ]:
            return True
    return False


def test_no_spec_block_is_a_class_that_only_fixes_its_parents_setting() -> None:
    """A fixed setting is listed with its parent in BLOCKS (a partial), never its own class."""
    tree = ast.parse(Path(lab.blocks.__file__).read_text(encoding="utf-8"))
    shims = [
        n.name
        for n in ast.walk(tree)
        if isinstance(n, ast.ClassDef) and _only_fixes_its_parents_setting(n)
    ]
    assert shims == []
