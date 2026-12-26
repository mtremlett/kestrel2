"""pooled_search - A FEW SETTINGS FIXED BEFOREHAND, EACH SCORED OVER MANY LINES AT ONCE.

Handed a family's settings (written down before any run), each with its later-year daily gains
after costs on every held line of a kind, it joins a setting's lines into one book, an equal share
a line each day, and sets that book's mean day over its widened error against the luck mark the
count of settings tried sets. The settings that reach it are the finds; the count tried is told
beside them. It reads the gains it is handed and nothing else of the desk."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from lab import judge_luck, judge_tries


@dataclass(frozen=True)
class Pooled:
    """The settings that reached the luck mark, the count tried, and the mark."""

    finds: tuple[str, ...]
    tries: int
    mark: float


def search(books: dict[str, NDArray[np.float64]]) -> Pooled:
    """Score each setting's lines (rows of days, equal share each) pooled; `finds` reach the mark"""
    if not books:
        raise ValueError("a pooled search needs at least one setting")
    mark = judge_tries.mark(len(books))
    finds = tuple(k for k, lines in books.items() if judge_luck.stand(lines.mean(axis=0)) >= mark)
    return Pooled(finds, len(books), mark)
