"""The buy gate's own list of what it refuses, and the deep night that reads it."""

from __future__ import annotations

import ast
import inspect
from pathlib import Path

import pytest
from test_simcitycmd import NOW, saved  # noqa: F401 - the rehearsal lines stand in for the store

from desk import orders, orders_parts2, simcity, simcitycmd

#: what the night's own promises judge on the days it lives, so never named: its reckoning of the
#: buys, its count each day of the lines held and entered, and the broker never short
JUDGED = {"loss limits", "room", "open risk", "lines held", "new lines a day"}
JUDGED |= {"sales past the shares held"}
TOLD = "Limits of the buy gate no promise of this night judges: "


def _refusals() -> dict[str, int]:
    """Each function the gate reaches in its two modules, and how many refusals it raises."""
    found: dict[str, ast.FunctionDef] = {}
    for module in (orders, orders_parts2):
        tree = ast.parse(inspect.getsource(module))
        found |= {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    todo, counts = ["gate"], dict[str, int]()
    while todo:
        name = todo.pop()
        if name in counts:
            continue
        inside = list(ast.walk(found[name]))
        counts[name] = sum(
            isinstance(n, ast.Raise)
            and isinstance(n.exc, ast.Call)
            and getattr(n.exc.func, "id", "") == "Refused"
            for n in inside
        )
        called = {getattr(n.func, "id", "") for n in inside if isinstance(n, ast.Call)}
        todo += sorted(called & found.keys())
    return {name: count for name, count in counts.items() if count}


def test_orders_buy_limits_name_every_refusal_of_the_buy_gate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The deep night, lived by its command, names each limit of the gate its promises do not
    judge, read from the gate's list as it prints; and the list has words for every refusal."""
    told = getattr(orders, "BUY_LIMITS", {})
    want = _refusals()
    assert {name: len(words) for name, words in told.items()} == want
    said = [words for each in told.values() for words in each]
    assert all(words.strip() and "," not in words for words in said), said
    assert {*JUDGED, "correlation", "liquidity"} <= set(said), said
    for part in ("new lines", "buys a line"):
        assert any(part in words for words in said), part

    monkeypatch.setattr(orders, "BUY_LIMITS", {**told, "planted": ("a planted limit",)})
    monkeypatch.setattr(simcity, "WORLDS", range(1))
    simcitycmd.main(["--full"], {"KESTREL2_DATA": str(tmp_path)}, lambda: NOW)
    (line,) = [x for x in capsys.readouterr().out.splitlines() if x.startswith(TOLD)]
    named = line.removeprefix(TOLD).rstrip(".").split(", ")
    assert named == [w for w in dict.fromkeys((*said, "a planted limit")) if w not in JUDGED]
