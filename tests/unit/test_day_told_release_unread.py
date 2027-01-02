"""day_told: his release file that cannot be read never calls the whole-book sale by itself."""

from datetime import date
from decimal import Decimal
from pathlib import Path

from desk import day, day_parts, day_told, goflat, venues
from desk.book_parts import add
from desk.orders import Charges, Settings

DAYS = venues.sessions("LSE", date(2026, 9, 1), date(2026, 9, 30))
ROOM, FREE = Settings(Decimal(100_000)), Charges(*[Decimal(0)] * 5)


def _keep(root: Path, on: date, pounds: int) -> None:
    made = day.Record(on, Decimal(pounds), FREE, Decimal(0), (), Decimal(0), 0)
    assert add(root / day.RECORDS, day.HEADER, [day_parts._row(made)])


def _asked(root: Path, on: int, file: bytes | None) -> tuple[bool, str]:
    """His release file as given (None: taken away); whether the day sells all, and what it told."""
    release, told = root / day_parts.FALL_RELEASE, list[str]()
    release.unlink(missing_ok=True)
    if file is not None:
        release.write_bytes(file)
    day_parts._alert(root, DAYS[on], ROOM, lambda _n, words: told.append(words))
    day_told._peak_fall(root, DAYS[on], ROOM, None)
    return (root / goflat.FLAG).exists(), " | ".join(told)


def _fallen(root: Path) -> Path:
    """A book that fell 30,000, then made 1,000 on the day of his release."""
    root.mkdir()
    for on, pounds in enumerate((0, -30_000, 0, 1_000)):
        _keep(root, DAYS[on], pounds)
    return root


def test_a_release_that_cannot_be_read_calls_no_sale_the_last_one_read_would_not(
    tmp_path: Path,
) -> None:
    freed, bad = f"{DAYS[3]}\n".encode(), b"yes, go on\n"
    root = _fallen(tmp_path / "read")
    assert not _asked(root, 5, freed)[0], "his release is read: the old fall calls nothing"
    for unread in (bad, b"\xff\xfe2\x000\x00"):
        sold, told = _asked(root, 4, unread)
        assert not sold, f"a file that cannot be read called the whole-book sale: {told}"
        assert day_parts.FALL_RELEASE in told, f"he is not told his release is unread: {told}"
    why = day_parts.restart(root, ROOM, DAYS[4], {})
    assert day_parts.FALL_RELEASE in str(why), f"the buys still wait on his file: {why}"
    _keep(root, DAYS[4], -26_000)
    assert _asked(root, 5, bad)[0], "a quarter lost since the last release read is still sold"

    assert _asked(_fallen(tmp_path / "never"), 5, bad)[0], "none ever read: the whole fall"

    later = f"{DAYS[9]}\n".encode()
    for name, gone in (("taken away", None), ("emptied", b""), ("dated ahead", later)):
        root = _fallen(tmp_path / name)
        assert not _asked(root, 5, freed)[0]
        assert _asked(root, 5, gone)[0], f"a release {name} lifts nothing, as today"
        (root / goflat.FLAG).unlink()
        assert _asked(root, 5, bad)[0], f"a release {name} is not brought back by a bad file"
