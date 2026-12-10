"""The supervisor's watcher: told when no supervisor lives past a restart, never for one."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import Mock

import pytest

from desk import messenger, watcher
from desk.supervisor import _only

T0 = datetime(2026, 11, 22, 8, tzinfo=UTC)


def test_the_watcher_raises_when_the_supervisor_receipt_is_stale(tmp_path: Path) -> None:
    say = Mock()
    assert not watcher.watched(tmp_path, T0, say)  # first look: noted
    assert not watcher.watched(tmp_path, T0 + watcher.RESTART_GRACE / 2, say)
    late = T0 + watcher.RESTART_GRACE
    assert watcher.watched(tmp_path, late, say)
    say.assert_called_once()
    assert say.call_args.args[0] == "supervisor 2026-11-22 08"  # the hour names it
    assert "Sun 22 Nov 08:00" in say.call_args.args[1]


@pytest.mark.parametrize("text", ["", "2026-11-22T08:00:00"])
def test_a_watcher_note_that_is_no_utc_moment_is_refused_naming_its_path(
    tmp_path: Path, text: str
) -> None:
    (tmp_path / watcher.WATCHER_NOTE).write_text(text)
    with pytest.raises(ValueError, match=watcher.WATCHER_NOTE):
        watcher.watched(tmp_path, T0, Mock())


def test_a_supervisor_that_lives_is_never_told_and_clears_the_note(tmp_path: Path) -> None:
    say = Mock()
    watcher.watched(tmp_path, T0, say)
    with _only(tmp_path, "supervisor"):
        assert not watcher.watched(tmp_path, T0 + timedelta(hours=2), say)
    assert not (tmp_path / watcher.WATCHER_NOTE).exists()
    say.assert_not_called()


def test_a_look_tells_him_once_of_a_daily_message_never_delivered(tmp_path: Path) -> None:
    post = Mock(side_effect=range(1, 99))
    evening = datetime(2026, 11, 16, 22, tzinfo=UTC)  # a Monday, after the evening's hour
    with _only(tmp_path, "supervisor"):
        assert not watcher.look(tmp_path, evening, post)
        told = [call.args[0] for call in post.call_args_list]
        assert any("DESK SILENT" in text and "Evening" in text for text in told)
        sent = post.call_count
        assert not watcher.look(tmp_path, evening + timedelta(minutes=5), post)
    assert post.call_count == sent  # told once, never again


def test_a_supervisor_gone_while_telegram_refuses_is_emailed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    refusing = Mock(side_effect=messenger.Undelivered("no"))
    mail = Mock()
    monkeypatch.setattr(messenger, "telegram", Mock(return_value=refusing))
    monkeypatch.setattr(messenger, "smtp", Mock(return_value=mail))
    env = {"SMTP_HOST": "mail.example"}
    for _ in range(messenger.DOWN):  # the door record already at DOWN strikes
        with pytest.raises(messenger.Undelivered):
            watcher.doors(env, tmp_path, T0)("earlier")
    mail.reset_mock()
    watcher.watched(tmp_path, T0, Mock())  # first look: noted
    gone = T0 + watcher.RESTART_GRACE
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    with pytest.raises(messenger.Undelivered):  # the command a human runs reaches the email door
        watcher.main([str(tmp_path)], clock=lambda: gone)
    assert mail.call_count == 1 and "Sun 22 Nov 08:00" in mail.call_args.args[1]
    assert watcher.doors({}, tmp_path, gone) is refusing  # no SMTP_ setting: Telegram alone


def test_the_command_refuses_other_words_and_a_local_moment(tmp_path: Path) -> None:
    with pytest.raises(SystemExit):
        watcher.main([])
    with pytest.raises(ValueError, match="UTC"):
        watcher.watched(tmp_path, datetime(2026, 11, 22, 8), Mock())
