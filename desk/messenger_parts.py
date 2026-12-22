"""messenger_parts - what the messenger is built of, apart from its record and its doors to
Telegram: the refusal of a door, the seconds a round gives its doors, the soundness of a
message, the daily message's hours and the email door. Whoever needs them imports them from
desk.messenger."""

from __future__ import annotations

import smtplib
import ssl
import time as clocks
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from email.message import EmailMessage
from typing import ParamSpec, TypeVar

from desk.bars_parts import StoreWait
from desk.bars_read import within

SECONDS = 30  #: wait per step
DOOR_SECONDS = 5.0  #: the most a round waits on his doors, all its messages together
SUMMARY_SECONDS = 20.0  #: the most the evening's summary email waits: the markets are shut
P = ParamSpec("P")
T = TypeVar("T")
SMTP = ("SMTP_HOST", "SMTP_PORT", "SMTP_USER", "SMTP_PASS", "SMTP_TO")
Mail = Callable[[str, str], None]  #: the email door: a subject and the words, or Undelivered


class Undelivered(Exception):
    """The door did not take a message: it has no number on the record, and is asked again."""


class Unsure(Undelivered):
    """A call cut short: the message may have arrived, and its answer was not waited for."""


class Patience:
    """The seconds a round gives its doors in all, whatever a door does (a name lookup has no
    limit of its own): one that has not answered when they are spent is Unsure, and after that
    none is tried. The call left behind is a daemon's: it never holds the process's exit."""

    def __init__(self, seconds: float) -> None:
        self.seconds = self.left = seconds

    def __call__(self, door: Callable[P, T]) -> Callable[P, T]:
        """The door, held to what is left of the seconds; its answer or its error is its own."""

        def go(*args: P.args, **kwargs: P.kwargs) -> T:
            if self.left <= 0:
                raise Undelivered(f"not tried: the round's {self.seconds:g} s for messages went")
            began, told = clocks.monotonic(), f"his door, given {self.seconds:g} s a round,"
            try:
                return within(self.left, told, lambda _held: door(*args, **kwargs))
            except StoreWait as slow:
                self.left = 0  #: spent, though a wait may end a tick early
                raise Unsure(f"may have arrived: {slow}") from None
            finally:
                self.left -= clocks.monotonic() - began

        return go


def sound(at: datetime, name: str, text: str) -> None:
    """Refuse a moment not in UTC, or a message without a name or words."""
    if at.utcoffset() != timedelta(0) or not name.strip() or not text.strip():
        raise ValueError(f"the message {name!r} at {at}: no UTC time, name or words")


@dataclass(frozen=True)
class Daily:
    """A message owed on every day a venue of the desk's trades, by hours on a UK clock."""

    name: str
    start: time  #: not sent before: he sleeps, or a market has not closed five minutes since
    owed: time  #: not delivered by then, and the desk is silent


def email_door(env: Mapping[str, str]) -> Mail | None:
    """The one rule of the email door: no SMTP_ setting, no door (None); any set, all five."""
    return smtp(env) if any(env.get(name, "").strip() for name in SMTP) else None


def smtp(env: Mapping[str, str]) -> Mail:
    """THE EMAIL DOOR, from the five SMTP_ settings of the environment (one missing is refused
    by name, never shown). A server that refuses is Undelivered, in words that never hold the
    password. Port 465 speaks TLS from the first byte, any other starts it by STARTTLS."""
    if missing := [name for name in SMTP if not env.get(name, "").strip()]:
        raise ValueError(f"no {' or '.join(missing)} in the desk's environment: his to set")
    host, given, user, secret, to = (env[name].strip() for name in SMTP)
    if not given.isdigit() or not 1 <= (port := int(given)) <= 65535:
        raise ValueError(f"SMTP_PORT is no port number from 1 to 65535 ({given!r}): his to set")
    # judged once, on entry (A2), never at the first send
    tls_first = port == 465

    def mail(subject: str, text: str) -> None:
        note, tls = EmailMessage(), ssl.create_default_context()
        note["Subject"], note["From"], note["To"] = subject, user, to
        note.set_content(text)
        try:
            server = (
                smtplib.SMTP_SSL(host, 465, timeout=SECONDS, context=tls)
                if tls_first
                else (smtplib.SMTP(host, port, timeout=SECONDS))
            )
            with server:
                if not tls_first:
                    server.starttls(context=tls)
                server.login(user, secret)
                server.send_message(note)
        except (OSError, smtplib.SMTPException) as lost:
            why = f"{type(lost).__name__}: {lost}".replace(secret, "(his password)")
            raise Undelivered(f"{host} did not take the email: {why[:200]}") from None

    return mail
