"""messenger - THE DESK'S ONE VOICE. Every word the desk says to the operator goes through one
door, to his phone by Telegram, and onto one delivery record. A message has a name. It goes
on the record as asked before the door is tried, so a record that cannot be written stops it
unsaid; once the door takes it Telegram's own number is kept, and under that name it is never
sent again. One the door did not take is an error raised, and is asked again (`waiting`): a
round does its trading first, and no message fails it (desk/running_say.py). The record is
one SQLite file: the desk and the watch outside it are two processes, each write whole.

Two messages are owed on every day a venue of the desk's trades, each by an hour on a UK
clock (he sleeps 22:00 to 08:00). THE MORNING MESSAGE, from 05:40, owed by 05:50:
whether anything the desk can ask before the open would stop today's orders. THE EVENING
MESSAGE, from 21:05, owed by 21:15: fills, blocked signals, the week's cost against its net
profit, what is held, the last day on record. One that is late still goes, until 22:00.

THE ALARM ON SILENCE (`watch`), from outside the desk's process: a daily message not
delivered by its hour is told to him, once. Each says the kill switch and halts (_gate).
THE EMAIL FALLBACK (with_mail, summary): after two Telegram refusals every line also goes by
email; one summary each day."""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from collections.abc import Callable, Iterator, Mapping
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from http.client import HTTPException
from itertools import pairwise
from pathlib import Path
from typing import NamedTuple
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from desk import (
    book,
    clearance,
    day,
    day_told,
    gateway,
    halt,
    kill,
    pnl,
    streak,
    trade_review,
    venues,
)
from desk.broker import Fill
from desk.gateway import Known
from desk.halt import Blocker
from desk.lines import LINES, POLLED_LINES, TRADED
from desk.messenger_parts import DOOR_SECONDS, Daily, Mail, Patience, Unsure, sound
from desk.messenger_parts import SECONDS as SECONDS
from desk.messenger_parts import Undelivered as Undelivered
from desk.messenger_parts import smtp as smtp
from desk.orders import Leg, Refused, leg_of, strategy_of
from desk.strategy_credits import said
from desk.supervisor import WAIT

MESSAGES = "messages.db"
TABLES = (
    "CREATE TABLE IF NOT EXISTS messages (at, name PRIMARY KEY, number, text)",
    "CREATE TABLE IF NOT EXISTS mails (at, name PRIMARY KEY, text)",  #: each email sent
    "CREATE TABLE IF NOT EXISTS cuts (name PRIMARY KEY, at)",  #: calls cut short, by message
    "CREATE TABLE IF NOT EXISTS rounds (at PRIMARY KEY)",  #: each round the desk made whole
    "CREATE TABLE IF NOT EXISTS door (id INTEGER PRIMARY KEY CHECK (id = 1), fails)",
)
ASK = (
    "INSERT INTO messages VALUES (:at, :name, NULL, :text) "
    "ON CONFLICT (name) DO UPDATE SET at = :at, text = :text WHERE number IS NULL"
)
HOST = "api.telegram.org"
#: The bot's key and his chat's id: his alone, kept outside the repository and given to the
#: desk in its environment. The key's shape is checked on entry, so a bad paste is refused by
#: name and never reaches an address, where an error could show it.
SECRETS = ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID")
BOT_KEY = re.compile(r"[0-9]+:[A-Za-z0-9_-]+")
READ, LIMIT = 65536, 4096  #: most bytes read, most characters sent
CUT = " ... (cut short here: the whole of it is on the desk's delivery record)"
SILENT = (
    "🚨 DESK SILENT\n{} message, {:%a %d %b}: owed by {:%H:%M} UK, not on the delivery record "
    "at {:%H:%M}\nThe watcher is checking the desk's supervisor and will start it through its task"
)
CAME_LATE = "🕒 {} message came late, not missing: sent {:%H:%M} UK, owed by {:%H:%M}"
CLEAR = (
    "✅ Ready for today (paper)\nGateway answered · account check clean · kill switch off, drilled"
)
BEFORE_CHECK = (
    "⏳ Not checked yet: the day's account check runs from {:%H:%M} UK, and its verdict follows"
)
NOT_TRADING = "🚨 The desk is not trading: no fill on the ledger for today by 09:30 UK"
NOT_READY = "⛔ NOT ready: the desk would send NO order today"
PUT_BACK = "; put back "  #: where day._bare's reason names the stop to put back
STALE = "⚠️ Paper Gateway not ready just now: ledger as last read ({})"
Post = Callable[[str], int]  #: the door: words to his phone, Telegram's number for them back
SHORT_LINES = 5  #: the most lines a morning that stops the day takes on his phone
DOWN = 2  #: strikes
MAIL_SECONDS = 3.0  #: the most the fallback email holds back the Telegram try after it
AGAIN = timedelta(hours=1)  #: how long a message that may have arrived is not sent again
REPEAT = "🔁 Repeat, it may have reached you at {:%H:%M}: "
UNSET = "his to set"  #: said of a door with no key: a fault of the desk's, not a lost message
HOUR_WORD = "pnl"  #: the first word of each hour's profit message
MISSED = "📭 Profit messages your phone never confirmed: {} UK\n"
WAITED_LINE = "📭 Messages today that waited for your phone: {}\n"


@dataclass(frozen=True)
class Delivery:
    """One message the door took, as the record keeps it."""

    at: datetime  #: when the desk asked for it, in UTC
    name: str  #: the message's own name: one delivery under each
    number: int  #: Telegram's own number for it
    text: str  #: every word of it, though the door cuts what Telegram would refuse for length

    def __post_init__(self) -> None:
        sound(self.at, self.name, self.text)
        if type(self.number) is not int or not 0 < self.number < 2**63:
            raise ValueError(f"the message {self.name!r}: {self.number!r} is not Telegram's number")


MORNING = Daily("morning", time(5, 40), time(5, 50))  #: owed 10 minutes on: alarmed in 15 (MSG-08)
EVENING = Daily("evening", time(21, 5), time(21, 15))
NOT_YET = "is not yet recorded"  #: the evening message's words for a day with no record yet
IDLE_WAIT = timedelta(minutes=90)  #: from a day's first open to the word that it is not trading
ROUND_GAP = "⏱️ Longest gap between rounds: {}\n"  #: in the evening message, each day
NO_ROUND = "not known, no round kept"  #: said on the record alone, his phone has no room
SLEEPS = time(22)  #: the hour he sleeps, on a UK clock: from then a late daily message is not sent


def telegram(env: Mapping[str, str]) -> Post:
    """THE ONE REAL DOOR: his phone, by Telegram's bot service, with the key and chat id the
    environment gives; one missing or of no key's shape is refused here by name, never shown.
    A post is Undelivered unless Telegram says yes with the message's number, each step inside
    SECONDS. Its words never hold the key, only the refusal's number and Telegram's description."""
    missing = [name for name in SECRETS if not env.get(name, "").strip()]
    if missing:
        raise ValueError(f"no {' or '.join(missing)} in the desk's environment: {UNSET}")
    key, chat = (env[name].strip() for name in SECRETS)
    if not BOT_KEY.fullmatch(key):
        raise ValueError(f"{SECRETS[0]} is not a bot key: {UNSET} again")
    secret = key.partition(":")[2]  #: the half that is secret, however an address spells it

    def post(text: str) -> int:
        form = urlencode({"chat_id": chat, "text": text}).encode()
        request = Request(f"https://{HOST}/bot{key}/sendMessage", data=form)  # noqa: S310 - https
        code, why = "", "an answer the desk cannot read"
        try:
            try:
                with urlopen(request, timeout=SECONDS) as reply:  # noqa: S310 - one fixed host
                    said = json.loads(reply.read(READ))
            except HTTPError as refused:  #: Telegram refuses in JSON too, with its description
                code = f"refused, {refused.code}: "
                said = json.loads(refused.read(READ))
        except (OSError, HTTPException, ValueError) as lost:  #: the network's, or no JSON
            said = {"description": f"no answer the desk can read ({lost})"}
        match said:
            case {"ok": True, "result": {"message_id": int(number)}} if not code:
                return number
            case {"description": str(told)}:
                why = told[:200]
        #: raised clear of the network's own error, which holds the address and so the key
        raise Undelivered(f"{HOST} did not deliver: {code}{why}".replace(secret, "(his key)"))

    return post


@contextmanager
def _record(root: Path) -> Iterator[sqlite3.Connection]:
    """The delivery record, opened: each statement is written whole or not at all."""
    root.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(root / MESSAGES, timeout=WAIT, isolation_level=None)) as record:
        for table in TABLES:
            record.execute(table)
        yield record


def deliveries(root: Path) -> tuple[Delivery, ...]:
    """Every message the door took, in the order first asked. One asked that the door has
    not taken is not among them. No record is a desk that has said nothing."""
    with _record(root) as record:
        taken = "SELECT at, name, number, text FROM messages WHERE number IS NOT NULL"
        rows = record.execute(f"{taken} ORDER BY rowid").fetchall()
    return tuple(Delivery(datetime.fromisoformat(at), *rest) for at, *rest in rows)


def ask(root: Path, now: datetime, owed: Mapping[str, str]) -> None:
    """Messages put on the record as asked, name to words, no door tried: each waits there
    until a door takes it. One already delivered under its name is left as it is."""
    if not owed:
        return
    for name, text in owed.items():
        sound(now, name, text)
    with _record(root) as record:
        rows = ({"at": now.isoformat(), "name": name, "text": text} for name, text in owed.items())
        record.executemany(ASK, rows)


class Asked(NamedTuple):
    """A message on the record that no door has taken."""

    at: datetime  #: when it was last asked for
    name: str
    text: str
    cut: datetime | None  #: when a call for it was cut short, so it may have arrived


def waiting(root: Path) -> tuple[Asked, ...]:
    """Every message no door has taken, in the order first asked."""
    with _record(root) as record:
        rows = record.execute(
            "SELECT m.at, m.name, m.text, c.at FROM messages m LEFT JOIN cuts c USING (name) "
            "WHERE m.number IS NULL ORDER BY m.rowid"
        ).fetchall()
    when = datetime.fromisoformat
    return tuple(Asked(when(at), n, t, when(cut) if cut else None) for at, n, t, cut in rows)


def _cut(root: Path, now: datetime, name: str, alarm: bool) -> str:
    """What a message whose last call was cut short opens with, "" for any other. One that is
    no alarm is not sent again within AGAIN of the cut: he may have it."""
    for asked in waiting(root):
        if asked.name == name and asked.cut:
            if not alarm and now - asked.cut < AGAIN:
                raise Unsure(f"{name} may have arrived at {asked.cut:%H:%M} UTC: not sent again")
            return REPEAT.format(venues.uk_time(asked.cut))
    return ""


_RAW = re.compile(
    r"(?:,?\s*(?:\b(?:commit|row|pull request|PR)\s+)?"
    r"(?:\b(?=[0-9a-f]*[0-9])(?=[0-9a-f]*[a-f])[0-9a-f]{7,40}\b|\bRB-\d+\b|#\d+))",
    re.IGNORECASE,
)


def plain(text: str) -> str:
    """The words as his phone gets them: no commit mark, register row or pull request number."""
    return _RAW.sub("", text).strip()


def send(
    root: Path,
    now: datetime,
    name: str,
    text: str,
    post: Post,
    alarm: bool = False,
    phone: str = "",
) -> Delivery:
    """A MESSAGE THROUGH THE ONE DOOR, ONCE. It is written on the record as asked first: a
    record that cannot be written stops it unsaid. Already delivered under its name, it is not
    sent again. Else it goes, cut where Telegram would refuse its length, and its number is
    kept; phone, when given, is what his phone gets in its place, the record keeping text whole.
    Undelivered, it stays asked and goes at the next asking; one whose call was cut short
    may have arrived, so it goes again saying so, an alarm at once, any other after AGAIN. A
    moment not in UTC, or no words, is refused."""
    sound(now, name, text)
    opens = _cut(root, now, name, alarm)
    with _record(root) as record:
        record.execute(ASK, {"at": now.isoformat(), "name": name, "text": text})
        kept = "SELECT at, number, text FROM messages WHERE name = ?"
        at, number, words = record.execute(kept, (name,)).fetchone()
        if number is None:
            said = opens + plain(phone or words)
            try:
                number = post(said if len(said) <= LIMIT else said[: LIMIT - len(CUT)] + CUT)
            except Unsure:
                record.execute("INSERT OR REPLACE INTO cuts VALUES (?, ?)", (name, now.isoformat()))
                raise
            Delivery(datetime.fromisoformat(at), name, number, words)  #: or no number is kept
            record.execute("UPDATE messages SET number = ? WHERE name = ?", (number, name))
    return Delivery(datetime.fromisoformat(at), name, number, words)


def _today(daily: Daily, now: datetime) -> tuple[str | None, datetime]:
    """The daily message's name today, None on a day no venue trades; and the UK moment."""
    sound(now, daily.name, daily.name)
    local = venues.uk_time(now)
    day_ = local.date()
    trades = any(venues.sessions(v, day_, day_) for v in {line.venue for line in LINES})
    return (f"{daily.name} {day_}" if trades else None), local


def _goes(daily: Daily, now: datetime) -> tuple[str | None, str]:
    """The name the daily message goes under now (none off-day, early, asleep), and its opening."""
    name, local = _today(daily, now)
    icon = "🌅" if daily is MORNING else "🌙"
    opens = f"{icon} {daily.name.capitalize()} {local:%a %d %b %H:%M} UK"
    return (name if daily.start <= local.time() < SLEEPS else None), opens


def _awaiting(root: Path, now: datetime) -> bool:
    """Is the day's account check not yet due (before gateway.WAKES UK) and not begun today
    (UTC)? Then it is still to come; after the wake an unbegun check is a stop."""
    begun = any(check.at.date() == now.date() for check in clearance.checks(root)[-1:])
    return venues.uk_time(now).time() < gateway.WAKES and not begun


def stops(root: Path, now: datetime, known: Known) -> tuple[str, ...]:
    """What the desk can ask before the open that would stop every order today, each in its
    refuser's words: kill switch on, no drill this month, account check not clean, gateway not
    ready. The send path also asks what the broker lists (desk/placing.py)."""
    unchecked = None
    try:
        clearance.require(root, now, "today's orders")
    except Refused as refusal:
        unchecked = str(refusal)
    drilled = kill.drilled(root, now.date())
    undrilled = f"the kill switch was not drilled in the last {kill.DRILL_DAYS} days"
    reasons = (book.killed(root), None if drilled else undrilled, unchecked)
    return (*filter(None, reasons), *(() if known else (known.words,)))


def rounded(root: Path, now: datetime) -> None:
    """A round the desk made whole, kept for the evening's longest gap."""
    with _record(root) as record:
        record.execute("INSERT OR IGNORE INTO rounds VALUES (?)", (now.isoformat(),))


def _gap(root: Path, today: date) -> str:
    """The longest time today without a round, from the first market's open to the last one's
    close, on a UK clock. The day the record itself begins is counted from its first round: what
    ran before it is not known, nor is any gap while no round is kept."""
    markets = {line.venue for line in LINES}
    hours = [venues.hours(v, today) for v in markets if venues.sessions(v, today, today)]
    start, end = min(h.open for h in hours), max(h.close for h in hours)
    with _record(root) as record:
        kept = [datetime.fromisoformat(at) for (at,) in record.execute("SELECT at FROM rounds")]
    if not kept or min(kept) >= end:
        return ROUND_GAP.format(NO_ROUND)
    times = [max(start, min(kept)), *sorted(at for at in kept if start < at < end), end]
    wide, since, till = max((b - a, a, b) for a, b in pairwise(times))
    span = f"{venues.uk_time(since):%H:%M} to {venues.uk_time(till):%H:%M}"
    return ROUND_GAP.format(f"{wide // timedelta(minutes=1)} min, {span}")


def _state(root: Path, today: date | None = None) -> str:
    """What the desk holds, by its ledger, and the last day it published a record of; with
    today given (the evening), a day not yet on record is said so before that last day."""
    held = ", ".join(f"{symbol} {shares}" for symbol, shares in book.positions(root).items())
    now = f"📒 Held: {held or 'nothing'}"
    kept = day.records(root)
    if not kept:
        return f"{now}\n📅 No day on the desk's record yet"
    last, since = kept[-1], ""
    if last.profit is None:
        ours = day_told.differ(last)
        parts = [f"book differs from broker on {', '.join(ours)}"] if ours else []
        parts += [name for name in last.mismatches if name not in ours]  #: only a price is missing
        told = f"⏸️ No profit published: {'; '.join(parts)}"
    else:
        since = " (withheld days before it)" if any(r.mismatches for r in kept[-2:]) else ""
        told = (
            f"{_made('Book', last.profit)} after £{last.costs.total:,.2f} costs\n"
            f"{_made('Holding the market', last.market)}\n{_goal(last)}"
        )
    verdict = f"{'counts' if last.counts else 'does not count'} · {streak.count(kept).says()}"
    open_ = f"\n📅 Today {today:%a %d %b} {NOT_YET}" if today and last.day != today else ""
    why = f"\n{day_told.lost(root, last)}" if today and not last.counts else ""
    told = f"{now}{open_}\n📅 Last day on record {last.day:%a %d %b}{since}\n{told}"
    return f"{told}\n🏁 Verdict: {verdict}{why}"


def _goal(last: day.Record) -> str:
    """How far the day's profit was from 100 and 1,000 pounds, and when under 100 its largest
    cause: the costs when the trades made 100 or more before them, else the trades."""
    profit = last.profit or Decimal(0)

    def gap(goal: int) -> str:
        far = goal - profit
        return f"£{abs(far):,.2f} {'short of' if far > 0 else 'over'} £{goal:,}"

    from desk.command import CAPITAL  #: command imports this
    from desk.risk import TRADING_DAYS_A_YEAR

    yearly = profit * TRADING_DAYS_A_YEAR / CAPITAL * 100
    told = f"🎯 {gap(100)} a day; {gap(1000)}\n📈 {yearly:.1f}% a year on the £{CAPITAL:,} pot"
    if profit >= 100:
        return told
    before = profit + last.costs.total
    if before >= 100:
        cause = f"costs of £{last.costs.total:,.2f}"
    else:
        cause = f"the trades {'made' if before >= 0 else 'lost'} £{abs(before):,.2f} before costs"
    return f"{told}\n🔎 Largest cause: {cause}"


def _gate(root: Path) -> str:
    """The kill switch's state and the halts in force, read only."""
    forced = (f"in force since {h.at:%Y-%m-%d %H:%M} UTC" for h in halt.in_force(root))
    on = "; ".join(forced) or "none"
    killed = (book.killed(root) or "off").replace("the kill switch is ", "")
    return f"🔌 Kill: {killed} · halts: {on}"


def _lost(root: Path, today: date) -> str:
    """The stops lost today and still to be put back (day._bare); none on a day without."""
    if halt.stopped(root, today) is None:
        return ""
    found = halt.morning(root, today)[Blocker.BOOK]
    back = [b.reason.rpartition(PUT_BACK)[2] for b in found if PUT_BACK in b.reason]
    return f"🔻 Lost stops to put back: {'; '.join(back)}\n" if back else ""


def _stopped(root: Path, today: date) -> str:
    """Each stop that filled today, with shares and price sold, average bought, and the result
    after every cost (book.round_trips); no word, and no pricing asked, on a day with none."""
    if not any(
        f.day == today and leg_of(f.order_id, f.quantity) is Leg.STOP for f in book.fills(root)
    ):
        return ""
    by_fill: dict[str, list[book.RoundTrip]] = {}
    for trip in book.round_trips(root, TRADED):
        if trip.sell.day == today and leg_of(trip.sell.order_id, trip.sell.quantity) is Leg.STOP:
            by_fill.setdefault(trip.sell.execution_id, []).append(trip)
    told = []
    for trips in by_fill.values():
        sold, shares = trips[0].sell, sum(t.sell.quantity for t in trips)
        paid = sum(t.buy.price * t.buy.quantity for t in trips) / -shares
        result = _made("Result", sum((t.profit for t in trips), Decimal(0)))
        told.append(
            f"🛑 {sold.symbol}'s stop filled: {-shares} sold @ {sold.price:,.2f} "
            f"(bought {paid:,.2f})\n{result} after costs\n"
        )
    return "".join(told)


def _extras(root: Path, today: date) -> str:
    """Blocked signals today; the last 7 days' costs against net profit (MSG-13, NS-14)."""
    week = [r for r in day.records(root) if 0 <= (today - r.day).days < 7]
    blocked = sum(r.stopped or 0 for r in week if r.day == today)
    costs = sum((r.costs.total for r in week), Decimal(0))
    net = _made("Net profit", sum((r.profit or Decimal(0) for r in week), Decimal(0)))
    told = f"💷 Costs, last 7 days: £{costs:,.2f}\n{net} in them\n" if week else ""
    return (f"🚧 Blocked signals today: {blocked}\n" if blocked else "") + told


def _made(who: str, amount: Decimal) -> str:
    return f"{pnl.icon(amount)} {who} {'lost' if amount < 0 else 'made'} £{abs(amount):,.2f}"


def _heat(root: Path, capital: Decimal) -> str:
    """The last day's heat (pounds lost were every stop hit), in pounds and share of capital."""
    heat = next((r.heat for r in day.records(root)[-1:]), None)
    if heat is None:
        return ""
    return f"\n🔥 Stops held at its end: heat £{heat:,.0f} ({heat / capital:.1%})"


def _short(opens: str, causes: list[str], root: Path) -> str:
    """The morning as his phone gets it: two lines on a clear morning, else the desk is not
    ready and each cause follows, five lines at most, the rest counted."""
    head = opens.split(" ", 2)[2].replace(" UK", "")
    if not causes:
        kept = day.records(root)
        if not kept:
            last = "none on record yet"
        elif kept[-1].profit is None:
            last = f"{kept[-1].day:%a %d %b}: no profit published"
        else:
            last = f"{kept[-1].day:%a %d %b}: {_made('', kept[-1].profit).strip()}"
        return f"✅ Desk ready · {head}\n📅 Last day {last}"
    room = SHORT_LINES - 1
    shown = (
        causes if len(causes) <= room else [*causes[: room - 1], f"+{len(causes) - room + 1} more"]
    )
    return "\n".join([f"⛔ Desk NOT ready · {head}", *shown])


def morning(
    root: Path, now: datetime, known: Known, post: Post, capital: Decimal
) -> Delivery | None:
    """THE MORNING MESSAGE, once on each day a venue trades, from the hour he wakes: whether
    anything (stops) halts today's orders; what is held; stops lost and to be put back; the last
    day on record and its heat. known is the gateway just asked. None when none goes now."""
    name, opens = _goes(MORNING, now)
    if name is None:
        return None
    found, said = stops(root, now, known), CLEAR
    if found:  #: the account check still to come is said at any hour, alone it is no stop yet
        due = len(found) == 1 and _awaiting(root, now)
        head = BEFORE_CHECK.format(gateway.WAKES) if due else NOT_READY
        said = head + "".join(f"\n• {reason.rstrip('.')}" for reason in found)
    today = venues.uk_time(now).date()
    why = halt.said(root, today)
    halts = f"\n{why}" if why else ""
    gate = f"{_lost(root, today)}{_gate(root)}{halts}"
    told = f"{opens}\n{said}\n{gate}\n{_state(root)}{_heat(root, capital)}"
    lost_ = _lost(root, today).strip()
    causes = [r.rstrip(".") for r in found] + ([why] if why else []) + ([lost_] if lost_ else [])
    brief = _short(opens, [" ".join(c.split()) for c in causes], root)
    return send(root, now, name, told, post, phone=brief)


def _brief(
    root: Path, today: date, opens: str, known: Known, stopped: str, waited: str = "", gap: str = ""
) -> str:
    """The evening as his phone gets it (RB-705): the day's profit and its gap from 100 pounds
    in two lines of 60 characters; a stop filled, a halt, the kill switch, stops to put back,
    a gateway not ready, the longest gap between rounds, messages that waited and no profit
    published add a line each, in that order, five lines at most."""
    head = opens.split(" ", 2)[2].replace(" UK", "")
    last = next((r for r in day.records(root)[-1:] if r.day == today), None)
    causes = [f"🛑 {stopped.count('🛑')} stop(s) filled"] * bool(stopped)
    if halt.in_force(root):
        causes.append("⛔ Halt in force")
    if book.killed(root):
        causes.append("🔌 Kill switch on")
    back = " ".join(_lost(root, today).split())
    causes += [back] if back else []
    causes += [] if known else [f"⚠️ Gateway not ready: {known.words.rstrip('.')}"]
    known_gap = "" if NO_ROUND in gap else gap
    causes += [line for line in f"{known_gap}{waited}".split("\n") if line]
    if last is None or last.profit is None:
        first, second = f"🌙 ⏸️ {head}: no profit published", "🎯 £100 a day: not known"
        if last is None:  #: an older day on record is never told as no day at all
            kept = day.records(root)
            causes.append(
                f"📅 Today not on record yet; last {kept[-1].day:%a %d %b}"
                if kept
                else "📅 No day on the desk's record yet"
            )
    else:
        far = 100 - last.profit
        first = f"🌙 {_made('', last.profit).strip()} after costs · {head}"
        second = f"🎯 £{abs(far):,.2f} {'short of' if far > 0 else 'over'} £100 a day"
    room = SHORT_LINES - 2
    more = f"+{len(causes) - room + 1} more"
    shown = causes if len(causes) <= room else [*causes[: room - 1], more]
    rows = [first, second, *shown]
    told = "\n".join(row if len(row) <= 60 or "📭" in row else f"{row[:59]}…" for row in rows)
    return told + "\n" * bool(waited)


def evening(
    root: Path,
    now: datetime,
    known: Known,
    post: Post,
    late: int = 0,
    opening: trade_review.Opening = trade_review.unread,
) -> Delivery | None:
    """THE EVENING MESSAGE, once on each day a venue trades, five minutes after every market
    shuts: the day's fills, the longest gap between its rounds (_gap), what is held, the last
    day on record; and, if the gateway was not ready, that the ledger may be behind the
    broker; and how many of the day's messages waited for his phone (late); on the week's last
    trading day, the week's closed trades counted in a message of their own, a sale set beside
    its day's opening price (opening). None when none goes now."""
    name, opens = _goes(EVENING, now)
    if name is None:
        return None
    today = venues.uk_time(now).date()
    dealt = "".join(
        f"\n{'🟢 bought' if fill.quantity > 0 else '🔴 sold'} {abs(fill.quantity)} {fill.symbol}"
        for fill in book.fills(root)
        if fill.day == today
    )
    stale = "" if known else f"\n{STALE.format(known.words.rstrip('.'))}"
    fills = f"{_stopped(root, today)}🧾 Fills today{dealt or ': none'}\n{_lost(root, today)}"
    waited = _missed(root, now) + (WAITED_LINE.format(late) if late else "")
    gap = _gap(root, today)
    told = f"{opens}{stale}\n{fills}{_extras(root, today)}{gap}{waited}{_gate(root)}"
    told += f"\n{_state(root, today)}"
    brief = _brief(root, today, opens, known, _stopped(root, today), waited, gap)
    sent = send(root, now, name, told, post, phone=brief)
    sunday = today + timedelta(days=6 - today.weekday())
    venues_ = {line.venue for line in LINES}
    if not any(venues.sessions(v, today + timedelta(days=1), sunday) for v in venues_):
        words = trade_review.week_told(trade_review.week(root, today, opening))
        told_him = {d.name: d.text for d in deliveries(root)}
        words += trade_review.put_right(root, told_him, opening)
        send(root, now, f"week {today}", f"📋 {words}", post)
    return sent


def lost(root: Path, now: datetime, post: Post) -> Delivery | None:
    """WHY TODAY DID NOT COUNT, THE SAME EVENING (RB-572): the day's record is made after the
    evening message (21 Dec: 21:49, the message 21:06), so a lost day it could not tell is told
    once its record is kept, before he sleeps. None when there is nothing more to tell."""
    today, name = venues.uk_time(now).date(), _goes(EVENING, now)[0]
    kept = day.records(root)[-1:]
    if name is None or not kept or kept[0].day != today or kept[0].counts:
        return None
    if not any(d.name == name and NOT_YET in d.text for d in deliveries(root)):
        return None  #: the evening message is still to come, or told it
    told = day_told.lost(root, kept[0])
    return send(root, now, f"lost {today}", told, post, phone=_brief_lost(told))


def _brief_lost(told: str) -> str:
    """A lost day as his phone gets it (RB-705): the day, each cause in its own plain words, and
    the days lost of all, three lines; the program's own error text stays on the record."""
    first, *tally = told.split("\n")
    head = first.split(": ", 1)[0] + ":"
    causes = (day_told.BOOK, day_told.PRICE, day_told.HALT, day_told.UNSENT, day_told.CUT_OFF)
    said = [c for c in causes if c in first] or [day_told.UNNAMED]
    count = [row.split(" days:")[0] + " days" for row in tally if row.startswith("📊")]
    return "\n".join([head, "; ".join(said), *count])


def _missed(root: Path, now: datetime, this: str = "") -> str:
    """The hours whose profit message no door took and no message since has said so, but this
    one: a new hour's figure replaces an old one's, so a lost one is said, never dropped."""
    kinds = (HOUR_WORD, EVENING.name)
    asked = [a for a in waiting(root) if a.name.split()[0] == HOUR_WORD and a.name != this]
    said = max((d.at for d in deliveries(root) if d.name.split()[0] in kinds), default=None)
    days = venues.uk_time(now).date()
    lost = [venues.uk_time(a.at) for a in asked if said is None or a.at > said]
    each = (f"{at:%H}:00" if at.date() == days else f"{at:%a %d %b %H}:00" for at in lost)
    return MISSED.format(", ".join(each)) if lost else ""


def hourly(root: Path, now: datetime, words: Callable[[], str], post: Post) -> Delivery | None:
    """HIS HOUR_WORD PROFIT AND LOSS (desk/pnl.py), once in each UK hour a venue of the desk's
    trades, at the first asking; words is asked only for one not yet delivered, else None. A
    door that does not take it in a round's seconds, or hung on a message of this same round,
    fails nothing: None, and it is asked again at the hour's next step. It waits on the record
    either way; one its hour never delivered is said in the next message he gets (_missed)."""
    sound(now, HOUR_WORD, HOUR_WORD)
    if not any(venues.open_at(v, now) for v in {line.venue for line in LINES}):
        return None
    name = f"{HOUR_WORD} {venues.uk_time(now):%Y-%m-%d %H}"
    with _record(root) as record:
        taken = "SELECT 1 FROM messages WHERE name = ? AND number IS NOT NULL"
        if record.execute(taken, (name,)).fetchone():
            return None
    hung = any(asked.cut == now for asked in waiting(root))
    text = _missed(root, now, name) + words()
    if hung:
        ask(root, now, {name: text})
        return None
    try:
        return send(root, now, name, text, Patience(DOOR_SECONDS)(post))
    except Undelivered as lost:
        if UNSET in str(lost):
            raise
        return None


def fills(root: Path, now: datetime, post: Post) -> tuple[Delivery, ...]:
    """EACH FILL OF TODAY, TOLD ONCE (his 29 Nov), the zoo's and the desk's alike, at the first
    asking after the ledger holds it, London's found together in one line (his 29 Dec): each
    under the broker's own ids, a correction's revision dropped (book._revision), so never twice.
    A line not yet taken keeps its fills. The time is the moment told, within a step of the
    booking; the ledger keeps a fill's day, not its time.
    A fill of an earlier day is never told late. One that may have arrived holds back no other."""
    local, told, unsure = venues.uk_time(now), list[Delivery](), list[Unsure]()
    today = {
        book._revision(f.execution_id)[0]: f for f in book.fills(root) if f.day == local.date()
    }
    with _record(root) as record:
        names = [n for (n,) in record.execute("SELECT name FROM messages")]
    kept = {i: n for n in names if n.startswith("fill ") for i in n.split()[1:]}
    london = {line.symbol for line in POLLED_LINES if line.venue == "LSE"}
    new = [i for i in today if i not in kept]
    together = " ".join(i for i in new if today[i].symbol in london)
    lines: dict[str, list[Fill]] = {}
    for i, fill in today.items():
        alone = f"fill {i}"
        name = kept.get(i, f"fill {together}" if fill.symbol in london else alone)
        lines.setdefault(name, []).append(fill)
    for name, found in lines.items():
        words = f"{local:%H:%M} UK · " + "; ".join(map(_fill, found))
        try:
            told.append(send(root, now, name, words, post))
        except Unsure as cut:
            unsure.append(cut)
    if unsure:
        raise unsure[0]
    return tuple(told)


def _fill(fill: Fill) -> str:
    """A fill's words: ticker, rule, side, shares, price. An order id no rule reads
    from leaves the rule out, never its raw id (rule 13, his 23 Dec; pattern 20)."""
    try:
        rule = f"{strategy_of(fill.order_id)} · "
    except ValueError:
        rule = ""
    side, shares = ("BUY" if fill.quantity > 0 else "SELL"), abs(fill.quantity)
    many = f"{shares} share{'s' if shares != 1 else ''}"
    told = f"{fill.symbol} · {rule}{side} · {many} · {fill.price}"
    return told + said(rule.partition(" · ")[0])


def remind(root: Path, now: datetime, post: Post) -> Delivery | None:
    """His weekly login's reminder (gateway.reminder), once for each Sunday's due."""
    sound(now, "login", "login")
    due = gateway.reminder(now)
    return send(root, now, f"login {due.due:%Y-%m-%d}", due.line, post) if due else None


def watch(root: Path, now: datetime, post: Post) -> tuple[Delivery, ...]:
    """THE ALARM ON SILENCE, asked from outside the desk every few minutes: each daily message
    owed and not delivered is told to him, once, at any hour; one that comes after its alarm is
    then told as late, not missing, once. Given back: each alarm standing."""
    owed = [(d, *_today(d, now)) for d in (MORNING, EVENING)]
    with _record(root) as record:
        rows = record.execute("SELECT name, at FROM messages WHERE number IS NOT NULL")
        taken = dict(rows.fetchall())
    for d, name, _ in owed:
        if name in taken and f"silence {name}" in taken:
            came = venues.uk_time(datetime.fromisoformat(taken[name]))
            send(root, now, f"late {name}", CAME_LATE.format(d.name.title(), came, d.owed), post)
    return tuple(
        send(root, now, f"silence {name}", SILENT.format(d.name.title(), at, d.owed, at), post)
        for d, name, at in owed
        if name and at.time() >= d.owed and name not in taken
    )


def idle(root: Path, now: datetime, post: Post) -> Delivery | None:
    """ "THE DESK IS NOT TRADING", once on a day a venue trades, an hour and a half after the
    day's first open (09:30 UK when London trades), when the ledger holds no fill dated today.
    Telegram only; never at his night."""
    name, at = _today(MORNING, now)
    if name is None:
        return None
    first = min(
        venues.hours(venue, at.date()).open
        for venue in {line.venue for line in LINES}
        if venues.sessions(venue, at.date(), at.date())
    )
    told = venues.uk_time(first) + IDLE_WAIT
    traded = any(fill.day == at.date() for fill in book.fills(root))
    if traded or not told.time() <= at.time() < SLEEPS:
        return None
    words = NOT_TRADING.replace("09:30", f"{told:%H:%M}")
    return send(root, now, f"idle {name}", words, post)


def _mailed(root: Path, now: datetime, name: str, text: str, mail: Mail) -> None:
    """One email under its name, once, kept on the record only after the server took it."""
    sound(now, name, text)
    with _record(root) as record:
        if not record.execute("SELECT 1 FROM mails WHERE name = ?", (name,)).fetchone():
            mail(f"Kestrel desk: {name}", text)
            record.execute("INSERT INTO mails VALUES (?, ?, ?)", (now.isoformat(), name, text))


def with_mail(root: Path, now: datetime, post: Post, mail: Mail) -> Post:
    """THE FALLBACK: the Telegram door, counted. Each try is a strike on the record until it is
    taken, which clears them, so a try the round gave up on counts too; from DOWN strikes every
    line also goes by email, once, before Telegram is tried. A refused email does not stop
    Telegram, nor a slow one (MAIL_SECONDS); both refused, both reasons are raised."""

    def go(text: str) -> int:
        failed, line = "", "line " + hashlib.sha256(text.encode()).hexdigest()[:16]
        with _record(root) as record:
            strikes = (record.execute("SELECT fails FROM door").fetchone() or (0,))[0]
        try:
            if strikes >= DOWN:
                Patience(MAIL_SECONDS)(_mailed)(root, now, line, text, mail)
        except Undelivered as lost:
            failed = f"; {lost}"
        with _record(root) as record:
            record.execute("INSERT OR REPLACE INTO door VALUES (1, ?)", (strikes + 1,))
        try:
            number = post(text)
        except Undelivered as refused:
            raise Undelivered(f"{refused}{failed}") from None
        with _record(root) as record:
            record.execute("DELETE FROM door")
        return number

    return go


def summary(root: Path, now: datetime, mail: Mail) -> None:
    """THE DAILY SUMMARY EMAIL, whatever Telegram does, from the evening's hour."""
    name, opens = _goes(EVENING, now)
    if name:
        _mailed(root, now, f"summary {name}", f"{opens}\n{_state(root)}", mail)
