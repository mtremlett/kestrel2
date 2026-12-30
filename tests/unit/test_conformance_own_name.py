"""The order test starts under its own name, and by the broker door's name as before."""

import runpy
import sys
from pathlib import Path

import pytest


def test_the_order_test_starts_by_its_own_file_and_by_the_doors_name(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Both starts answer with words of use naming the new one, with no market named."""
    monkeypatch.setenv("KESTREL2_DATA", str(tmp_path))
    for module, argv in (("desk.conformance", []), ("desk.paper", ["--conformance"])):
        monkeypatch.delitem(sys.modules, module, raising=False)
        monkeypatch.setattr(sys, "argv", [module, *argv])
        with pytest.raises(SystemExit) as answer:
            runpy.run_module(module, run_name="__main__")
        assert "python -m desk.conformance" in str(answer.value)
