"""proof_alone - A RUNG'S PLANTED PROOF, MADE ALONE AND NAMED BY EVERY FILE IT CAN READ (RB-1044).

`python -m lab.proof_alone` says the name, and with a rung's name its answer too. A new process with
none of the caller's settings loads the ladder's door and nothing else. The name is a digest of
every file that loading brought in or read, the libraries and Python. The proof is then made in that
same process, FENCED: another module of ours, any file not named, a folder listed or a program
started ends it red. So no file outside the name had a part in an answer. The fence cannot see code
that only asks whether a file is there."""

from __future__ import annotations

import hashlib
import importlib
import os
import subprocess
import sys
from functools import cache
from importlib.metadata import distributions
from pathlib import Path
from types import FunctionType, ModuleType
from typing import Any

OWN_TREE = Path(__file__).resolve().parents[1]
DOOR = "lab.judge"
PASSED_ON = ("PATH", "SYSTEMROOT", "TEMP", "TMP", "TMPDIR")  #: a new process's whole environment
FINDERS = ("pkgutil", "importlib._bootstrap_external", "_frozen_importlib_external")


class Unnamed(BaseException):
    """The proof reached for something its name does not cover; no rung's own `except` takes it."""


class Watch:
    """What the process reads: first written down, then, once `fenced`, refused if not named."""

    def __init__(self) -> None:
        """Nothing read yet."""
        self.read: set[Path] = set()
        self.listed: set[Path] = set()
        self.refused: list[str] = []
        self.fenced = False
        homes = {Path(p) for p in (sys.prefix, sys.base_prefix)}
        self.python = tuple(homes | {p.resolve() for p in homes})

    def __call__(self, event: str, args: tuple[object, ...]) -> None:
        """Python's own audit hook: every open, listing, import and program started."""
        if event == "open" and isinstance(args[0], str | bytes | os.PathLike):
            path = Path(os.fsdecode(args[0])).resolve()
            if self._ours(path):
                self._reach(path, self.read)
        elif event in ("os.listdir", "os.scandir"):
            #: Python's own finder: what it finds is loaded, so read, or is not used
            where = args[0] if isinstance(args[0], str | bytes | os.PathLike) else "."
            folder = Path(os.fsdecode(where)).resolve()
            if self._ours(folder) and sys._getframe(1).f_globals.get("__name__") not in FINDERS:
                self._reach(folder, self.listed)
        elif event == "subprocess.Popen" or event.startswith(("os.exec", "os.posix_spawn")):
            self._refuse(f"a program started: {args[0]!r}")
        elif event == "import" and self.fenced and str(args[0]).startswith(("lab.", "desk.")):
            self._refuse(f"{args[0]}: loaded only while proving")

    def _ours(self, path: Path) -> bool:
        """Whether a file is neither Python's nor a library's (their versions are in the name, and
        the desk's own copy of them is a folder of the tree), nor a compiled copy of a source."""
        if not self.fenced and path.parent.name == "__pycache__":
            return False
        return not any(map(path.is_relative_to, self.python))

    def _reach(self, path: Path, seen: set[Path]) -> None:
        if self.fenced and path not in seen:
            self._refuse(f"{path}: read only while proving")
        seen.add(path)

    def _refuse(self, why: str) -> None:
        self.refused.append(why)  #: kept too, should something on the way swallow the refusal
        raise Unnamed(why)


def loaded(watch: Watch) -> str:
    """The name: a digest of what loading the door read, the libraries and Python."""
    sys.dont_write_bytecode = True
    libraries = sorted(f"{d.metadata['Name']}=={d.version}" for d in distributions())
    sys.addaudithook(watch)
    importlib.import_module(DOOR)
    for module in list(sys.modules.values()):
        path = Path(getattr(module, "__file__", None) or os.devnull).resolve()
        if path.is_relative_to(OWN_TREE) and watch._ours(path):
            watch.read.add(path)
    whole = hashlib.sha256(f"{sys.version}\n{sys.platform}\n{libraries}\n".encode())
    for path in sorted(watch.read | {Path(__file__).resolve()}):
        shown = path.relative_to(OWN_TREE) if path.is_relative_to(OWN_TREE) else path
        whole.update(f"{shown.as_posix()}\0".encode())
        text = path.read_bytes() if path.exists() else b"absent"  # bounded: a file loading read
        whole.update(hashlib.sha256(text).digest())
    for folder in sorted(watch.listed):
        there = sorted(p.name for p in folder.iterdir() if p.name != "__pycache__")
        whole.update(f"{there}\0".encode())
    return whole.hexdigest()


def stands(judge: ModuleType, rung: Any) -> bool:
    """The board's own question of a rung, `judge_board._stands`, word for word."""
    return bool(judge.standing((rung,), judge.DOOR_COLUMNS))


def question(judge: ModuleType, rung: Any) -> str:
    """What is asked of a rung: its marks, its markets, the answers they must give and who owns
    each market; the asker and the one who proves must mean the same, so a market's own maker is
    said by its name, never where it stands in one process's memory."""
    owned = sorted((w, judge.OWNER.get(w)) for w in rung.asked or judge.PLANTED)
    said = {
        w: f"{p.__module__}.{p.__qualname__}" if isinstance(p, FunctionType) else p
        for w, p in (rung.asked or {}).items()
    }
    whole = repr((rung.marks, said, judge.DOOR_COLUMNS.get(rung.name), owned))
    return hashlib.sha256(whole.encode()).hexdigest()


def main(args: list[str]) -> str:
    """The name; of a rung named, what was asked of it too, and 1 where its answers are right."""
    watch = Watch()
    by = loaded(watch)
    if not args:
        return by
    judge = sys.modules[DOOR]
    rung = next(r for r in judge.WRITTEN if r.name == args[0])
    watch.fenced = True
    held = stands(judge, rung)
    watch.fenced = False
    if watch.refused:
        raise Unnamed(watch.refused[0])
    return f"{by} {question(judge, rung)} {int(held)}"


def ask(*args: str, root: Path = OWN_TREE) -> list[str]:
    """What this file says, run in a new process of its own on the tree at `root`."""
    ran = subprocess.run(  # noqa: S603 - this Python, on this file
        [sys.executable, "-m", "lab.proof_alone", *args],
        capture_output=True,
        text=True,
        env={k: os.environ[k] for k in PASSED_ON if k in os.environ},
        cwd=root,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        check=False,
    )
    if ran.returncode:
        raise RuntimeError(
            f"a rung's proof made alone, {' '.join(args) or 'its name'}: {ran.stderr}"
        )
    return ran.stdout.split()


@cache
def name() -> str:
    """The name of the code as it is, worked out once a process."""
    return ask()[0]


def proved(judge: ModuleType, rung: Any) -> bool:
    """One rung's answer made now; refused when it is of other files or of another question."""
    by, of, held = ask(rung.name)
    if (by, of) != (name(), question(judge, rung)):
        raise RuntimeError(f"{rung.name}: proved alone, it is not the rung that was asked")
    return held == "1"


if __name__ == "__main__":
    sys.stdout.write(main(sys.argv[1:]) + "\n")
