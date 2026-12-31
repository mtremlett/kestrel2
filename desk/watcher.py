"""watcher - THE SUPERVISOR'S WATCHER, independent of it (OPS-03). The supervisor is restarted
weekly and may die between; `health` judges the jobs by their receipts, and a supervisor that
is gone is seen there only once a job is late. The watcher asks the system itself: the lock the
supervisor holds for its whole life is held, or the supervisor is not running. It reads no
receipt and runs no job, and is run from outside (whatever Windows starts beside the supervisor).

A restart is no fault: the first look that finds no supervisor is written down (`watched`), and
only a supervisor still gone RESTART_GRACE later is told, once in each UTC hour, through the
messenger's one door. One that is back clears the note."""

from __future__ import annotations

import os
import sys
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime, timedelta
from functools import partial
from pathlib import Path

from desk import messenger
from desk.messenger import Post
from desk.messenger_parts import SMTP
from desk.supervisor import Held, _only

WATCHER_NOTE = (
    "watcher.since"  #: when a look first found no supervisor, in UTC; gone when one is found
)
RESTART_GRACE = timedelta(minutes=10)  #: the longest a restart of the supervisor may take, untold
GONE_TOLD = (
    "The desk's supervisor has not been running since {:%a %d %b %H:%M} UTC: nothing runs the "
    "desk. Its Windows task starts the supervisor again at its next round."
)
WATCHER_USAGE = "python -m desk.watcher ROOT"
Clock = Callable[[], datetime]
_now: Clock = partial(datetime.now, UTC)


def running(root: Path) -> bool:
    """Whether a supervisor holds its lock in the desk's root: the system's word, not a file's."""
    try:
        with _only(root, "supervisor"):
            return False
    except Held:
        return True


def _noted(note: Path) -> datetime:
    """The UTC moment a note holds; a note that is not one is a ValueError naming its path."""
    text = note.read_text()  # bounded: one timestamp
    try:
        since = datetime.fromisoformat(text)
    except ValueError as err:
        raise ValueError(f"{note} holds {text!r}, no UTC moment: {err}") from err
    if since.utcoffset() != timedelta(0):
        raise ValueError(f"{note} holds {text!r}, no UTC moment: it has no zone")
    return since


def watched(root: Path, now: datetime, say: Callable[[str, str], object]) -> bool:
    """ONE LOOK. Given back: whether the supervisor is gone longer than a restart takes, in
    which case it is told (the hour is the message's name). A supervisor found running clears
    the note of its absence."""
    if now.utcoffset() != timedelta(0):
        raise ValueError(f"{now} is no moment in UTC: the watcher's note is in UTC alone")
    note = root / WATCHER_NOTE
    if running(root):
        note.unlink(missing_ok=True)
        return False
    if not note.exists():
        note.write_text(now.isoformat())
    since = _noted(note)
    if now - since < RESTART_GRACE:
        return False
    say(f"supervisor {now:%Y-%m-%d %H}", GONE_TOLD.format(since))
    return True


def look(root: Path, now: datetime, post: Post) -> bool:
    """ONE LOOK AT BOTH SILENCES: the supervisor gone (`watched`), and a daily message owed and
    never delivered (`messenger.watch`, told once each). Given back: whether the supervisor is gone.
    """
    gone = watched(root, now, partial(messenger.send, root, now, post=post))
    messenger.watch(root, now, post)
    return gone


def doors(env: Mapping[str, str], root: Path, now: datetime) -> Post:
    """HIS PHONE, and (paper-email-door-one-rule) behind it the email door whenever any SMTP_
    setting is set, as the desk's own step does; Telegram alone when none is."""
    post = messenger.telegram(env)
    if not any(env.get(name, "").strip() for name in SMTP):
        return post
    return messenger.with_mail(root, now, post, messenger.smtp(env))


def main(argv: Sequence[str], clock: Clock = _now) -> int:
    """THE COMMAND LINE (WATCHER_USAGE): one look; 1 when the supervisor is gone and he is told."""
    match argv:
        case [root]:
            now = clock()
            return int(look(Path(root), now, doors(os.environ, Path(root), now)))
        case _:
            raise SystemExit(WATCHER_USAGE)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
