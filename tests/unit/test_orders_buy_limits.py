"""orders: the buy gate keeps, beside itself, a few words for each refusal it can make."""

import ast
from pathlib import Path

from desk import orders, orders_parts2


def _refusals() -> dict[str, int]:
    """Each function the buy gate asks that refuses, with how many refusals it holds."""
    defs = {
        node.name: node
        for module in (orders, orders_parts2)
        for node in ast.parse(Path(str(module.__file__)).read_text(encoding="utf-8")).body
        if isinstance(node, ast.FunctionDef)
    }
    found: dict[str, int] = {}
    asked, waiting = set[str](), ["gate"]
    while waiting:
        name = waiting.pop()
        if name in asked or name not in defs:
            continue
        asked.add(name)
        for node in ast.walk(defs[name]):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                waiting.append(node.func.id)
            if isinstance(node, ast.Raise) and "Refused" in ast.dump(node):
                found[name] = found.get(name, 0) + 1
    return found


def test_orders_buy_limits_name_every_refusal_of_the_buy_gate() -> None:
    listed = getattr(orders, "BUY_LIMITS", {})
    assert {name: len(words) for name, words in listed.items()} == _refusals()
    assert all(word.strip() for words in listed.values() for word in words), listed
    said = [word for words in listed.values() for word in words]
    for limit in ("lines held", "correlation", "liquidity", "open risk", "room"):
        assert limit in said, said
    for part in ("new lines", "buys a line"):
        assert any(part in word for word in said), said
