"""The London round and the four-line holding's switch file, BALANCED: its buys share the round's
one list with the desk's own orders, and a bad file is told and buys nothing (RB-1009)."""

from __future__ import annotations

from pathlib import Path

import pytest
from test_running import MON, _desk

from desk import balanced, book, day, restop, rounds, running_notes

OWN = book.Sent("20261113-rsi2_pullback-IITU", 5, None)  #: the desk's own buy of the round
FOUR = b"VUAG SGLN CMOD IDTL\n"


def _lived(patch: pytest.MonkeyPatch, root: Path, wrote: bytes | None) -> tuple[list[object], str]:
    """London's open with that switch file: what ran, in order, and what he is told of it."""
    ran: list[object] = []

    def trade(*_: object, step: list[book.Sent], **__: object) -> tuple[book.Sent, ...]:
        ran.append("day")
        step.append(OWN)  #: as the real day does
        return (OWN,)

    patch.setattr(day, "trade", trade)
    patch.setattr(restop, "move", lambda *_: {})
    patch.setattr(balanced, "trade", lambda *a: ran.append(list(a[5])))
    desk = _desk(root)[0]
    if wrote is not None:
        (desk.root / "BALANCED").write_bytes(wrote)
    rounds._round(desk, None, "LSE", MON)  # type: ignore[arg-type]
    kept = running_notes.notes(desk.root)
    assert any(n.what == "orders LSE" and OWN.order_id in n.words for n in kept)
    return ran, "".join(n.words for n in kept if "BALANCED" in n.what)


@pytest.mark.parametrize("wrote", [FOUR, b"\xef\xbb\xbfIDTL CMOD SGLN VUAG\r\n\r\n", None])
def test_the_four_buys_are_capped_with_the_rounds_earlier_orders_and_wait_for_the_switch(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, wrote: bytes | None
) -> None:
    ran = ["day", [OWN]] if wrote else ["day"]
    assert _lived(monkeypatch, tmp_path, wrote) == (ran, "")


@pytest.mark.parametrize(
    ("wrote", "why"),
    [
        (b"VUAG IGLT\n", "'VUAG IGLT' is not"),
        (b"VUAG SGLN CMOD\n", "'VUAG SGLN CMOD' is not"),
        (FOUR.strip() + b" IDTL\n", "IDTL IDTL' is not"),
        (b"VUAG SGLN\nCMOD IDTL\n", "is not one line"),
        (b"", "'' is not one line"),
        (FOUR.decode().encode("utf-16"), "decode"),
    ],
)
def test_the_open_of_4_january_tells_a_bad_switch_file_and_runs_the_day(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, wrote: bytes, why: str
) -> None:
    """No file: nothing told; a bad one: told refused, none of the four bought, the day traded."""
    assert _lived(monkeypatch, tmp_path / "none", None) == (["day"], "")
    ran, told = _lived(monkeypatch, tmp_path / "bad", wrote)
    assert ran == ["day"] and why in told and "the four-line holding buys none" in told


@pytest.mark.parametrize("name", ["BALANCED", "INCUBATE"])
def test_a_switch_file_that_cannot_be_read_is_told_and_the_day_is_traded(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, name: str
) -> None:
    (tmp_path / name).mkdir()  #: a folder of the name: the disk refuses the read
    assert _lived(monkeypatch, tmp_path, None)[0] == ["day"]
    assert f"{name} refused" in {note.what for note in running_notes.notes(tmp_path)}
