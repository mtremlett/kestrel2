"""rule_sheet - WHICH ROWS KEEP TO THEIR AUTHOR'S PRINTED RULE, AND ON WHICH POINT THEY DO NOT
(RB-1119).

A row's sheet is `lab/cards/sheets/<id>.toml`, apart from the row's file so that no sheet moves a
row's freeze. It names its `source` and the five `SHEET_POINTS`. Each says whose it is (`author` or
`ours`), what is printed and, for the author's, the page; `row` names the parts of the row, by
dotted key, and the value each must hold. An author's point printed as "none" names instead the
parts the row must not have, `absent`, by dotted key (`no_stop` counts as not having one). An
author's point the row does not keep to makes the row LOOSE; ours never does. It is told and never a
vote."""

from __future__ import annotations

import tomllib
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from lab.card_rows import CARDS

SHEETS = CARDS / "sheets"  #: a file a row, named as the row is
SHEET_POINTS = ("entry", "exit", "stop", "universe", "size")
WHOSE = ("author", "ours")


def _toml(path: Path) -> dict[str, Any]:
    """One TOML file as written."""
    with path.open("rb") as written:
        return tomllib.load(written)


def _point(name: str, point: str, said: Any) -> None:
    """One point of the row's sheet, refused when it is unfinished."""
    if not isinstance(said, dict) or said.get("whose") not in WHOSE or not said.get("prints"):
        raise ValueError(f"{name}: its rule sheet lacks {point}, whose it is or what it prints")
    if said["whose"] == "author" and not said.get("page"):
        raise ValueError(f"{name}: its rule sheet gives no page for {point}")
    named = "absent" if said["prints"] == "none" else "row"
    if said["whose"] == "author" and not said.get(named):
        raise ValueError(f"{name}: its rule sheet names no part of the row for {point} ({named})")
    if unknown := sorted(set(said) - {"whose", "page", "prints", "row", "absent"}):
        raise ValueError(f"{name}: its rule sheet's {point} has unknown parts {unknown}")


def _sheet(path: Path) -> Mapping[str, Mapping[str, Any]]:
    """The five points of one sheet, refused by the row's name when any is unfinished."""
    name = path.stem
    try:
        raw = _toml(path)
    except tomllib.TOMLDecodeError as why:
        raise ValueError(f"{name}: its rule sheet cannot be read: {why}") from why
    if unknown := sorted(set(raw) - {"source", *SHEET_POINTS}):
        raise ValueError(f"{name}: its rule sheet has unknown parts {unknown}")
    if not raw.get("source"):
        raise ValueError(f"{name}: its rule sheet names no source")
    for point in SHEET_POINTS:
        _point(name, point, raw.get(point))
    return {point: raw[point] for point in SHEET_POINTS}


def _at(row: Any, key: str) -> object:
    """What the row, as written, holds at the dotted `key`; None, no TOML value, where nothing."""
    for part in key.split("."):
        if not isinstance(row, dict) or part not in row:
            return None
        row = row[part]
    return row


def _keeps(row: Any, said: Mapping[str, Any]) -> bool:
    """Whether the row holds every part the point names, and none it says must be absent."""
    return all(_at(row, key) == value for key, value in said.get("row", {}).items()) and all(
        _at(row, key) in (None, "no_stop") for key in said.get("absent", ())
    )


def _missed(path: Path) -> tuple[list[str], list[str]]:
    """The author's points the row does not keep to, and the points that are ours."""
    sheet, written = _sheet(path), CARDS / path.name
    if not written.is_file():
        raise ValueError(f"{path.stem}: a rule sheet with no row of that name")
    row = _toml(written)
    loose = [
        point
        for point, said in sheet.items()
        if said["whose"] == "author" and not _keeps(row, said)
    ]
    return loose, [point for point, said in sheet.items() if said["whose"] == "ours"]


def told(judged: Iterable[str]) -> tuple[str, ...]:
    """The count over the judged card rows, then a line for each sheet."""
    sheets = {path.stem: _missed(path) for path in sorted(SHEETS.glob("*.toml"))}
    names = set(judged)
    loose = sum(bool(sheets[name][0]) for name in names & set(sheets))
    head = f"RULE SHEETS: {len(names & set(sheets)) - loose} true, {loose} loose, "
    head += f"{len(names - set(sheets))} with no sheet, of {len(names)} card rows judged"
    lines = []
    for name, (missed, ours) in sheets.items():
        said = "TRUE to its author's sheet"
        if missed:
            said = f"LOOSE, not its author's {', '.join(missed)}; not counted against the author"
        if ours:
            said += f"; ours where the author prints nothing: {', '.join(ours)}"
        lines.append(f"  {name}: {said}{'' if name in names else ' (row not judged)'}")
    return head, *lines
