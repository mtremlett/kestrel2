"""One call of the pooled run takes every research list."""

from pathlib import Path
from typing import Any

import pytest

from lab import history_bars, pooled_run, universe


def test_one_call_runs_the_pooled_search_over_every_list_and_names_the_one_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def over(family: str, lines: Any, _door: Any, _first: Any, joined: Any, keep: Any) -> str:
        if keep[1] == "second":
            raise ValueError("no line held")
        assert joined.args[1] == keep[1]
        return f"{family} over {lines[0]} kept as {keep[1]}"

    lists = {"first": ("A",), "second": ("B",), "third": ("C",)}
    monkeypatch.setattr(universe, "LISTS", lists)
    monkeypatch.setattr(history_bars, "lines", lambda _home, among: among)
    monkeypatch.setattr(history_bars, "database", lambda home: home)
    monkeypatch.setattr(history_bars, "Daily", lambda *_, **__: None)
    monkeypatch.setattr(pooled_run, "over", over)
    env = {"KESTREL2_DATA": str(tmp_path)}
    assert pooled_run.main(["ema_cross", "every", "2018-01-02"], env) == 0
    said = capsys.readouterr().out
    one, three = "first: ema_cross over A kept as first", "third: ema_cross over C kept as third"
    assert one in said and three in said and said.index(one) < said.index(three)
    assert "second: refused, no line held" in said
