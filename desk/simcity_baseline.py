"""simcity_baseline - why a kept SimCity baseline is no longer fit to judge a night beside: code
he did not approve, a changed file of those that make its worlds, or moved bars. And, beside the
prices' fingerprint, the desk's own code's mark, with the words that set one night's beside
another's."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from hashlib import sha256
from pathlib import Path
from typing import Any

_DESK = Path(__file__).parent
#: SimCity's own files that deal a world's market, live its days and plant its faults (RB-943)
WORLD_FILES = (
    *(_DESK / f"simcity{end}.py" for end in ("", "_world", "_night", "_checks")),
    *(_DESK / f"simcity_{end}.py" for end in ("mishaps", "incidents")),
    *sorted((_DESK / "incidents").glob("*.py")),
)


def code(files: Sequence[Path]) -> dict[str, str]:
    """Each file's fingerprint, its line endings aside."""
    read = {f.name: f.read_bytes() for f in files}  # bounded: source files, line-capped
    lines = {name: text.replace(b"\r\n", b"\n") for name, text in read.items()}
    return {name: sha256(text).hexdigest() for name, text in lines.items()}


def desk_mark(root: Path = _DESK) -> str:
    """One mark of all the desk's own code: a file changed, come or gone and it is another."""
    files = sorted((f.relative_to(root).as_posix(), f) for f in root.rglob("*.py"))
    prints = (f"{name} {code([f])[f.name]}" for name, f in files)
    return sha256("\n".join(prints).encode()).hexdigest()


def rose_beside(at: str, desk: str, bars: str, tonight_bars: str) -> str:
    """The earlier night by its time, and whether the desk's code and the prices are as then."""
    pairs = (("desk code", desk, desk_mark()), ("prices", bars, tonight_bars))
    said = (
        f"{what} "
        + ("not kept that night" if not then else "the same" if then == now else "changed since")
        for what, then, now in pairs
    )
    return f"rows rose beside the night of {at}: {', '.join(said)}"


def unfit(
    kept: Mapping[str, Any], approved: str, bars: Mapping[str, str], files: Sequence[Path]
) -> str:
    """Why the kept baseline is set aside, naming the files or lines; "" while it is fit."""
    if kept["commit"] != approved:
        return f"not the approved {approved}"
    if "code" not in kept:
        return "no fingerprint of the code kept"
    if changed := _differ(kept["code"], code(files)):
        return f"code changed: {changed}"
    moved = _differ(kept["bars"], bars)
    return f"bars moved: {moved}" if moved else ""


def _differ(then: Mapping[str, str], now: Mapping[str, str]) -> str:
    """The names whose fingerprint changed, came or went."""
    return ", ".join(sorted(k for k in then.keys() | now if then.get(k) != now.get(k)))
