"""The kept store of a pass (PLUMB 10a-i): a piece is given back only under all that made it."""

from __future__ import annotations

from pathlib import Path

import pytest

from lab.judge_kept import Came, Store

PARTS = {"rule": "breakout", "n": "20", "prices": "v1", "code": "abc"}


def _made(count: list[int], body: bytes) -> bytes:
    """A maker that counts its calls."""
    count.append(1)
    return body


def test_a_piece_is_given_back_only_under_everything_that_made_it_and_one_cut_short_is_made_again(  # noqa: E501 - the check is named by the card
    tmp_path: Path,
) -> None:
    """Killed at three planted points the store begun again gives every finished piece back byte
    for byte and makes the unfinished one; one part changed misses that piece alone; a cut or
    altered piece is named REMADE and never given (PF59: a half-written piece is never read)."""
    pieces = [{**PARTS, "line": f"L{i}"} for i in range(5)]
    made: list[int] = []

    def run(store: Store, kill_at: int | None) -> list[bytes]:
        out = []
        for i, parts in enumerate(pieces):

            def make(i: int = i) -> bytes:
                if i == kill_at:
                    raise KeyboardInterrupt("killed")
                return _made(made, f"piece {i}".encode() * 100)

            out.append(store.keep(parts, make).data)
        return out

    for kill_at in (1, 3, 4):
        root = tmp_path / f"k{kill_at}"
        with pytest.raises(KeyboardInterrupt):
            run(Store(root), kill_at)
        assert not list(root.glob("*.aside"))
        made.clear()
        again = run(Store(root), None)
        assert len(made) == len(pieces) - kill_at  # the finished ones are not made again
        assert again == [f"piece {i}".encode() * 100 for i in range(5)]
    root = tmp_path / "k1"
    assert [Store(root).keep(p, lambda: b"never").came for p in pieces] == [Came.GIVEN] * 5
    # one part changed misses that piece alone, whichever part it is
    for key in PARTS:
        other = {**pieces[0], key: "changed"}
        assert Store(root).keep(other, lambda: b"new").came is Came.MADE
        assert Store(root).keep(pieces[1], lambda: b"never").came is Came.GIVEN
    # a piece cut short or altered under its own name is named and never given back
    victim_store = Store(root)
    name = victim_store.keep(pieces[2], lambda: b"x" * 50).name
    victim = root / f"{name}.piece"
    whole = victim.read_bytes()
    foreign = (root / f"{Store(root).keep(pieces[0], lambda: b'x').name}.piece").read_bytes()
    flipped = whole[:-1] + bytes([whole[-1] ^ 1])
    for bad in (whole[:-1], whole[:100], flipped, whole + b"?", foreign, b""):
        victim.write_bytes(bad)
        got = Store(root).keep(pieces[2], lambda: b"remade")
        assert (got.came, got.data) == (Came.REMADE, b"remade")
        assert Store(root).keep(pieces[2], lambda: b"never").data == b"remade"


def test_a_pass_killed_after_its_piece_was_written_aside_finds_nothing_at_the_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A kill between the write aside and the link leaves a stray file that is never read."""

    def killed(*_: object) -> None:
        raise KeyboardInterrupt("killed")

    with monkeypatch.context() as m:
        m.setattr("lab.judge_kept.os.link", killed)
        with pytest.raises(KeyboardInterrupt):
            Store(tmp_path).keep(PARTS, lambda: b"data")
    assert not list(tmp_path.glob("*.piece"))
    name = Store(tmp_path).keep(PARTS, lambda: b"data").name
    (tmp_path / f"{name}.piece").unlink()
    (tmp_path / f"{name}.1.aside").write_bytes(b"data")  # a stray left by a hard kill
    assert Store(tmp_path).keep(PARTS, lambda: b"fresh").came is Came.MADE
