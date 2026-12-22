"""THE CLOCK RATCHET. A unit test whose verdict is read off the wall clock goes red on a busy
PC and green on a quiet one: four timing tests in `test_keeper_live.py` blocked DATA's boxes
under load (stall cause 23, 13 Dec 2026), and a slow machine turned correct code red. The
fix is to count, meet at a barrier or an event, or hand the code a clock it is told the time by.

The ratchet counts the lines under `tests/` that read the real clock (a monotonic or
performance counter, or the wall time) and gives no reason on the same line. It may fall and
never rise, against main. A clock read that only ends a hang (a bound far over what the code
does, far under the limit it replaces) says so on the same line: `# clock: <why>`; a mark
with no reason after it counts. Judged one line at a time, so no mark excuses another line.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
#: the words are assembled from pieces, so this file never counts itself
READS = re.compile(r"\b(" + "mono" + "tonic|perf_" + "counter)\\(\\)|\\btime\\." + "time\\(\\)")
REASON = re.compile(r"#\s*clock:\s*\S+")
GUARDS = "tests/guards/"


def fragile(source: str) -> list[int]:
    """The line numbers that read the real clock with no same-line reason."""
    return [
        n
        for n, line in enumerate(source.splitlines(), 1)
        if READS.search(line) and not REASON.search(line)
    ]


def _git(*args: str) -> str:
    return subprocess.run(  # noqa: S603
        ["git", *args],  # noqa: S607
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    ).stdout


def _texts(ref: str, paths: list[str]) -> dict[str, str]:
    """Each file's text at a commit, all from ONE git process: one a file, 400 files, was 41 of
    the guards' 49 seconds on every local check (RB-549, 22 Dec)."""
    done = subprocess.run(  # noqa: S603
        ["git", "cat-file", "--batch"],  # noqa: S607
        cwd=ROOT,
        input="".join(f"{ref}:{path}\n" for path in paths).encode(),
        capture_output=True,
        check=True,
    )
    texts, at = dict[str, str](), 0
    for path in paths:  # an answer is "<sha> blob <size>\n<its bytes>\n"; another shape stops
        head = done.stdout.index(b"\n", at)
        _, kind, size = done.stdout[at:head].decode().split()
        assert kind == "blob", f"{ref}:{path} is a {kind}, not a file"
        at = head + 1 + int(size) + 1
        texts[path] = done.stdout[head + 1 : at - 1].decode("utf-8")
    assert at == len(done.stdout), "git answered more than was asked"
    return texts


def _tree(ref: str | None) -> dict[str, int]:
    """Each test file with its fragile lines, at a commit, or as the change stands (None)."""
    if ref is None:
        listed = _git("ls-files", "--cached", "--others", "--exclude-standard", "--", "tests")
    else:
        listed = _git("ls-tree", "-r", "--name-only", ref, "--", "tests")
    paths = [p for p in listed.splitlines() if p.endswith(".py") and not p.startswith(GUARDS)]
    if ref is None:
        files = {p: ROOT / p for p in paths}
        texts = {p: f.read_text(encoding="utf-8") if f.exists() else "" for p, f in files.items()}
    else:
        texts = _texts(ref, paths)
    found: dict[str, int] = {}
    for path, text in texts.items():
        if count := len(fragile(text)):
            found[path] = count
    return found


def test_a_planted_clock_read_is_counted_and_a_reasoned_one_is_not() -> None:
    """The detector itself, driven against planted lines (canon A7)."""
    read = "time." + "monotonic()"
    assert fragile(f"began = {read}\nassert {read} - began < 2\n") == [1, 2]
    assert fragile(f"assert {read} - began < 20  # clock: ends a hang\n") == []
    assert fragile(f"assert {read} - began < 20  # clock:\n") == [1]


def test_tests_that_read_the_real_clock_never_rise() -> None:
    """BLOAT, of flakiness: a test timed on the wall clock fails when the PC is busy. A change
    may take a clock read out of what it touches; it may not add one."""
    base = _git("merge-base", "HEAD", "origin/main").strip()
    before, now = _tree(base), _tree(None)
    grown = {p: (before.get(p, 0), n) for p, n in now.items() if n > before.get(p, 0)}
    assert sum(now.values()) <= sum(before.values()), (
        f"tests that read the real clock rise from {sum(before.values())} on main to "
        f"{sum(now.values())}; files that grew (main, now): {grown}. Count, meet at a barrier "
        "or an event, or inject a clock; a bound that only ends a hang says so on its line: "
        "`# clock: <why>`."
    )
