"""search_door - HOW A RULE OF THE FROZEN_CODE STRATEGY LIST REACHES THE BOARD.

A rule is a file, `lab/search_rule_<name>.py`, found by its name and never listed, holding
`decide(closes, days)`: the share of the account in each fund after each close (`search_sums`).
It is asked once, with the sessions' own days, and its decisions are kept by the board where every
rung reads them, the walk's year by year too, so a month's end is always the exchange's. A rule
not written, not frozen, changed since or too slow is refused by name."""

from __future__ import annotations

import hashlib
import importlib
import pkgutil
import tomllib
from datetime import date
from pathlib import Path

import numpy as np

import lab
from desk import venues
from lab import search_sums
from lab.judge_catalogue import Unfed
from lab.judge_strategies import KINDS, Grid

RULE_FILE = "search_rule_"
FROZEN_CODE = Path(__file__).with_name(
    "search_registered.toml"
)  #: its `[code]`: name = `code_mark`
MOST_CHANGES = 252  #: daily changes a rule may need, so each can be holding before 2008's crash
#: a made-up rise ends on this month end, inside the winter rule's months
RISE = venues.sessions("US", date(2006, 1, 3), date(2007, 11, 30))[-MOST_CHANGES - 1 :]


def names() -> tuple[str, ...]:
    """Every rule with a file, written or not: "search_rule_risk_trend" is "risk trend"."""
    found = sorted(m.name for m in pkgutil.iter_modules(lab.__path__))
    files = (name for name in found if name.startswith(RULE_FILE))
    return tuple(name.removeprefix(RULE_FILE).replace("_", " ") for name in files)


def _file(name: str) -> str:
    """The rule's module."""
    return f"lab.{RULE_FILE}{name.replace(' ', '_')}"


def _text(file: str | Path) -> str:
    """One small file's text, its line ends alike on every machine."""
    return Path(file).read_text(encoding="utf-8")  # bounded: one source file


def code_mark(name: str) -> str:
    """The digest a rule is frozen under: its own file and the shared sums'."""
    files = (importlib.import_module(_file(name)).__file__, search_sums.__file__)
    text = "\0".join(_text(str(f)) for f in files)
    return hashlib.sha256(text.encode()).hexdigest()


def _asked(name: str, closes: Grid, days: tuple[date, ...]) -> Grid:
    """The rule's answer in basis points, refused unless it is a day by fund grid it may hold."""
    shares = importlib.import_module(_file(name)).decide(closes, days)
    if shares.shape != closes.shape:
        raise ValueError(f"{name}: its shares are {shares.shape}, the closes {closes.shape}")
    try:
        return search_sums.basis_points(shares)
    except ValueError as why:
        raise ValueError(f"{name}: {why}") from why


def _slow(name: str) -> bool:
    """Whether the rule still holds nothing after the most daily changes it may need, on funds that
    all rise every day, each faster than the last and all faster than cash."""
    day, fund = np.arange(MOST_CHANGES + 1)[:, None], np.arange(KINDS)
    steps = 0.001 + 0.00005 * fund + 0.0005 * (-1.0) ** (day // (fund + 1))
    steps[:, -1] = 0.0001
    closes = np.round(1e6 * np.exp(np.cumsum(steps, axis=0))).astype(np.int64)
    return not _asked(name, closes, RISE)[-1].any()


def refusal(name: str) -> str | None:
    """Why the rule may not be judged, or None."""
    if not hasattr(importlib.import_module(_file(name)), "decide"):
        return "it is not written yet"
    frozen = tomllib.loads(_text(FROZEN_CODE))["code"] if FROZEN_CODE.exists() else {}
    if name not in frozen:
        return f"it is not frozen in {FROZEN_CODE.name}"
    if frozen[name] != code_mark(name):
        return "its code or the shared sums changed since it was frozen"
    if _slow(name):
        return f"it needs more than {MOST_CHANGES} daily changes before it can hold"
    return None


def decided(name: str, closes: Grid, days: tuple[date, ...]) -> Grid:
    """What a frozen rule holds after each close, in basis points of the account a fund, the days
    being the closes' own sessions, one each, rising; a rule that may not be judged is `Unfed`."""
    if len(days) != len(closes) or list(days) != sorted(set(days)):
        raise ValueError(f"{name}: needs the sessions' own days, one a close, rising")
    if (why := refusal(name)) is not None:
        raise Unfed(f"{name} is refused: {why}")
    return _asked(name, closes, days)
