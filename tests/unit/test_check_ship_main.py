"""A change is pushed with today's main in it, so its first GitHub check can count."""

from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

import pytest

import check


@pytest.mark.parametrize("main_line", ["a new file", "a clash"])
def test_a_change_is_pushed_with_todays_main_in_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, main_line: str
) -> None:
    """26 of 28 lane changes of 28 and 29 Dec were pushed behind main and checked twice."""

    def git(*args: str, cwd: Path = tmp_path / "pc") -> str:
        command = ["git", "-c", "user.name=t", "-c", "user.email=t@t", *args]
        done = subprocess.run(command, cwd=cwd, check=True, capture_output=True, text=True)  # noqa: S603
        return done.stdout.strip()

    hub, pc = tmp_path / "hub", tmp_path / "pc"
    hub.mkdir()
    (hub / "a.txt").write_text("one\n")
    for words in (["init", "-q", "-b", "main"], ["add", "-A"], ["commit", "-q", "-m", "main"]):
        git(*words, cwd=hub)
    git("clone", "-q", str(hub), str(pc), cwd=tmp_path)
    git("checkout", "-q", "-b", "lane/x")
    for key, value in (("user.name", "t"), ("user.email", "t@t")):
        git("config", key, value)
    (hub / ("b.txt" if main_line == "a new file" else "a.txt")).write_text("main moved\n")
    git("add", "-A", cwd=hub)
    git("commit", "-q", "-m", "main moved", cwd=hub)
    (pc / "a.txt").write_text("the change\n")

    for name, stand_in in {
        "ROOT": pc,
        "tidy": lambda _: None,
        "fetch_seconds": lambda: None,
        "_kept": dict,
        "ship_steps": lambda *_: [],
        "_in_turn": lambda _: 0,
        "_proof": lambda *_: [],
        "_do": lambda command: git(*command[1:]) if command[0] == "git" else None,
    }.items():
        monkeypatch.setattr(check, name, stand_in)
    asked = argparse.Namespace(ship="fix(x): y", claim=["*"], body=None, ticks="x")
    assert check._ship_asked(asked, argparse.ArgumentParser()) == 0

    pushed = git("log", "--format=%s", "lane/x", cwd=hub).splitlines()
    assert "fix(x): y" in pushed
    assert ("main moved" in pushed) == (main_line == "a new file")
    assert git("status", "--porcelain") == "", "a clash is left half merged"
