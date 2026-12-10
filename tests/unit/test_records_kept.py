"""The backup: the desk's csv records copied twice with hashes, a restore drilled each quarter."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from desk.day_parts import FALL_RELEASE
from desk.records_kept import FIRST, SECOND, back_up, drill, drill_due, verify

NOW = datetime(2026, 11, 16, 3, 0, tzinfo=UTC)


def _desk(tmp_path: Path) -> tuple[Path, Path]:
    data = tmp_path / "data"
    (data / "desk").mkdir(parents=True)
    (data / "desk" / "ledger.csv").write_text("a,b\n1,2\n", encoding="utf-8")
    (data / "desk" / "records.csv").write_text("day\n2026-11-13\n", encoding="utf-8")
    return data, data / "desk"


def test_two_verified_copies_then_a_drill_that_restores_and_catches_damage(tmp_path: Path) -> None:
    data, root = _desk(tmp_path)
    assert drill_due(data, NOW)
    first, second = back_up(root, NOW, data)
    assert first.parent.name == FIRST and second.parent.name == SECOND
    assert (second / "ledger.csv").read_text(encoding="utf-8") == "a,b\n1,2\n"
    scratch = tmp_path / "scratch"
    assert drill(data, NOW, scratch) == 2
    assert not drill_due(data, NOW + timedelta(days=91))
    assert drill_due(data, NOW + timedelta(days=92))
    (second / "records.csv").write_text("day\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="records.csv"):
        verify(second)


def test_a_drill_with_no_backup_kept_names_the_folder_it_looked_in(tmp_path: Path) -> None:
    data, _ = _desk(tmp_path)
    with pytest.raises(FileNotFoundError, match=SECOND):
        drill(data, NOW, tmp_path / "scratch")
    (data.parent / SECOND).mkdir()
    with pytest.raises(FileNotFoundError, match=SECOND):
        drill(data, NOW, tmp_path / "scratch")


def test_a_drills_log_with_no_moment_is_refused_naming_its_path(tmp_path: Path) -> None:
    data, _ = _desk(tmp_path)
    log = data / FIRST / "drills.log"
    log.parent.mkdir(parents=True)
    for text in ("", "2 files restored\n"):
        log.write_text(text, encoding="utf-8")
        with pytest.raises(ValueError, match="drills.log"):
            drill_due(data, NOW)


def test_back_up_refuses_with_nothing_to_copy_or_for_a_moment_already_kept(tmp_path: Path) -> None:
    data, root = _desk(tmp_path)
    with pytest.raises(FileNotFoundError, match="nothing to back up"):
        back_up(tmp_path, NOW, data)
    back_up(root, NOW, data)
    with pytest.raises(FileExistsError, match="already kept"):
        back_up(root, NOW, data)


def test_a_leftover_partial_copy_that_cannot_be_removed_is_raised_by_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    data, root = _desk(tmp_path)
    stamp = NOW.strftime("%Y%m%dT%H%M%SZ")
    leftover = data / FIRST / f"{stamp}.partial"
    leftover.mkdir(parents=True)

    def refuse(path: Path, ignore_errors: bool = False) -> None:
        if not ignore_errors:
            raise PermissionError(13, "held open", str(path))

    monkeypatch.setattr("desk.records_kept.shutil.rmtree", refuse)
    with pytest.raises(PermissionError, match=r"\.partial"):
        back_up(root, NOW, data)
    assert not (data.parent / SECOND).exists()


def test_the_backup_copies_the_mornings_lists_of_blockers_beside_the_csv_records(
    tmp_path: Path,
) -> None:
    data, root = _desk(tmp_path)
    (root / "blocked").mkdir()
    (root / "blocked" / "2026-11-13.csv").write_text("order_id,why\nx1,halt\n", encoding="utf-8")
    first, second = back_up(root, NOW, data)
    for copy in (first, second):
        kept = copy / "blocked" / "2026-11-13.csv"
        assert kept.read_text(encoding="utf-8") == "order_id,why\nx1,halt\n"
        assert verify(copy) == 3  # two records and one morning's list, each hashed
    assert drill(data, NOW, tmp_path / "scratch") == 3
    (second / "blocked" / "2026-11-13.csv").write_text("order_id,why\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="2026-11-13.csv"):
        verify(second)  # a damaged list is caught like any record


def test_the_backup_keeps_his_fall_release_beside_the_csv_records(tmp_path: Path) -> None:
    data, root = _desk(tmp_path)
    (root / FALL_RELEASE).write_text("2026-11-10\n", encoding="utf-8")
    first, second = back_up(root, NOW, data)
    for copy in (first, second):
        assert (copy / FALL_RELEASE).read_text(encoding="utf-8") == "2026-11-10\n"
        assert verify(copy) == 3  # two records and his release, each hashed
    assert drill(data, NOW, tmp_path / "scratch") == 3
    (second / FALL_RELEASE).write_text("2026-11-01\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match=FALL_RELEASE):
        verify(second)  # a changed release is caught like any record
