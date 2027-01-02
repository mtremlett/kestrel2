"""The A-GATE's number for the rehearsals: how many of December's eighteen faults one lives."""

import ast
from pathlib import Path

import pytest

from desk import rehearse

ROOT = Path(__file__).resolve().parents[2]
WANTED = 15  #: his 22 Dec: the A-GATE asks fifteen of the eighteen


def _calls(file: Path, name: str) -> set[str]:
    """What the file's top-level test of that name calls; empty where it has no such test."""
    tests = [n for n in ast.parse(file.read_text(encoding="utf-8")).body if hasattr(n, "name")]
    inside = [c for t in tests if t.name == name for c in ast.walk(t) if isinstance(c, ast.Call)]
    return {getattr(c.func, "attr", getattr(c.func, "id", "")) for c in inside}


def test_the_rehearsals_say_how_many_of_decembers_eighteen_faults_they_live_and_name_the_rest(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert hasattr(rehearse, "DECEMBER"), "nothing says which of December's faults are rehearsed"
    faults = rehearse.DECEMBER
    assert [f.number for f in faults] == list(range(1, 19)), "each of the eighteen, once, in order"
    for f in faults:
        assert f.words, f"fault {f.number} is not said in words"
        if f.scene:
            file, _, name = f.scene.partition("::")
            assert _calls(ROOT / file, name), f"fault {f.number}: no such rehearsal, {f.scene}"
    caught = [f for f in faults if f.scene]
    assert {8, 14} <= {f.number for f in caught}, "a fault main already rehearses is left out"
    code = rehearse.main()
    said = capsys.readouterr().out
    assert f"{len(caught)} of 18" in said and f"{WANTED} needed" in said, said
    for f in faults:
        assert (f.words in said) is (not f.scene), f"only a fault with no rehearsal is named: {f}"
    assert code == int(len(caught) < WANTED), "short of the mark is not a pass"
