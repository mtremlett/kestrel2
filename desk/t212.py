"""t212 - THE ONE CLIENT FOR TRADING 212, READ-ONLY BY CONSTRUCTION (R-RUNNER-17). It reads
an account's cash, its holdings, its pending orders and its order history, and nothing else: the
messages it can send are the fixed list T212_PATHS, every one a GET, and no order, change, cancel
or write exists in it. Two accounts: the DEMO one for paper trading and the LIVE one, his own, whose
holdings, prices and fills desk.t212_track reads every five minutes (his approval, 20 Dec
2026). What it reads is shown to him and is never fed to a trading decision.

The key comes only from the environment it is given (TRADING212_<SIDE>_API_KEY and
_API_SECRET), once, on entry; it is never kept, logged or put in an error. A refused key is
one line naming the side and the answer's code, never a value. The wire is a function
handed in (`Wire`), so a test speaks to a fake and the real one is `fetch`."""

from __future__ import annotations

import json
from base64 import b64encode
from collections import Counter
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import Enum
from functools import partial
from http.client import HTTPException, HTTPSConnection
from pathlib import Path
from typing import Any, TypeVar
from urllib.parse import urlsplit

#: Every message this client can send, and the only ones: each a GET of a path.
T212_PATHS = (
    "/equity/account/cash",
    "/equity/portfolio",
    "/equity/history/orders",
    "/equity/metadata/instruments",
    "/equity/orders",
)
HISTORY_PAGES = 20  #: the most pages of history one reading follows
TIMEOUT = 30  #: seconds a message may take
KEY_FILE = "t212_live.json"  #: his key file's name in the data folder
Read = TypeVar("Read")
Wire = Callable[[str, Mapping[str, str]], bytes]  #: (address, headers) -> the answer's body


class Side(Enum):
    """Which account: its base address and the name of its keys in the environment."""

    DEMO = "https://demo.trading212.com/api/v0"
    LIVE = "https://live.trading212.com/api/v0"


class Refused(Exception):
    """Trading 212 refused, was unreachable, or answered what the desk does not understand."""


@dataclass(frozen=True)
class Cash:
    """An account's cash: free to use, and the account's total."""

    free: Decimal
    total: Decimal


@dataclass(frozen=True)
class Holding:
    """A position held: its ticker, quantity, average price paid, price now and first fill,
    the prices in the instrument's own currency (pence for a GBX line)."""

    ticker: str
    quantity: Decimal
    average: Decimal
    current: Decimal
    since: datetime


@dataclass(frozen=True)
class Fill:
    """An order in the history: what was filled, at what price, and when."""

    ticker: str
    quantity: Decimal
    price: Decimal
    status: str
    when: datetime


@dataclass(frozen=True)
class Stop:
    """A pending order to sell at a stop: its ticker, the shares it sells (above zero) and its
    level, in the instrument's own currency."""

    ticker: str
    quantity: Decimal
    level: Decimal


#: The kinds of pending order Trading 212 names, and whether each is a stop. A kind not here is
#: refused, so a stop of a new kind is never read as no stop.
PENDING_KINDS = {"LIMIT": False, "MARKET": False, "STOP": True, "STOP_LIMIT": True}


def authorization(side: Side, env: Mapping[str, str]) -> str:
    """The Basic header for a side from its two environment variables, or a Refused naming
    which variable is missing (never a value)."""
    names = [f"TRADING212_{side.name}_API_{part}" for part in ("KEY", "SECRET")]
    missing = [name for name in names if not env.get(name)]
    if missing:
        raise Refused(f"Trading 212 {side.name}: {', '.join(missing)} not set")
    token = ":".join(env[name] for name in names)
    return "Basic " + b64encode(token.encode()).decode()


def keys(env: Mapping[str, str], kept: Path) -> dict[str, str]:
    """The environment, with each side's two key names it lacks taken from his key file under
    the data folder (never the repository, which is public); no file is the environment alone.
    No value is ever shown."""
    names = [f"TRADING212_{s.name}_API_{p}" for s in Side for p in ("KEY", "SECRET")]
    filed = (
        json.loads(kept.read_text(encoding="utf-8")) if kept.is_file() else {}  # bounded: 4 keys
    )
    return {**env, **{n: str(filed[n]) for n in names if n in filed and not env.get(n)}}


def fetch(address: str, headers: Mapping[str, str]) -> bytes:
    """The real wire: one GET over HTTPS to an address of its own Side. A refusal is a Refused
    naming the answer's code, not the key."""
    if not address.startswith(tuple(side.value for side in Side)):
        raise Refused(f"Trading 212: {address.split('?')[0]} is no address of its own")
    place = urlsplit(address)
    link = HTTPSConnection(place.netloc, timeout=TIMEOUT)
    try:
        link.request("GET", f"{place.path}?{place.query}", headers=dict(headers))
        answer = link.getresponse()
        body = answer.read()  # bounded: one answer of the API, never a growing file
    except (OSError, HTTPException) as error:
        raise Refused(f"Trading 212 unreachable at {place.path}: {error}") from None
    finally:
        link.close()
    if answer.status >= 400:
        raise Refused(f"Trading 212 answered {answer.status} to {place.path}")
    return body


class Client:
    """Read-only access to one account: `cash`, `holdings`, `fills`, `stops` and
    `instruments`."""

    def __init__(self, side: Side, env: Mapping[str, str], wire: Wire = fetch) -> None:
        self._side, self._wire = side, wire
        self._headers = {"Authorization": authorization(side, env)}
        self._names: dict[str, tuple[str, str]] = {}

    def _get(self, path: str) -> Any:
        if path.split("?")[0] not in T212_PATHS:
            raise Refused(f"Trading 212: {path} is not one of the desk's messages")
        body = self._wire(self._side.value + path, self._headers)
        try:
            return json.loads(body)
        except ValueError:
            raise Refused(f"Trading 212 {self._side.name}: {path} answered no JSON") from None

    def cash(self) -> Cash:
        """The account's free and total cash."""
        answer = self._get(T212_PATHS[0])
        return _read(
            T212_PATHS[0], lambda: Cash(Decimal(str(answer["free"])), Decimal(str(answer["total"])))
        )

    def holdings(self) -> tuple[Holding, ...]:
        """Every position held."""
        answer = self._get(T212_PATHS[1])
        return _read(
            T212_PATHS[1],
            lambda: tuple(
                Holding(
                    row["ticker"],
                    Decimal(str(row["quantity"])),
                    Decimal(str(row["averagePrice"])),
                    Decimal(str(row["currentPrice"])),
                    _when(row["initialFillDate"]),
                )
                for row in answer
            ),
        )

    def fills(self) -> tuple[Fill, ...]:
        """The order history, newest first, following its pages up to HISTORY_PAGES."""
        found: list[Fill] = []
        path: str | None = T212_PATHS[2] + "?limit=50"
        for _ in range(HISTORY_PAGES):
            if not path:
                break
            answer = self._get(path)
            found.extend(_read(path, partial(_page, answer)))
            path = answer.get("nextPagePath")
            path = path.removeprefix("/api/v0") if path else None
        return tuple(found)

    def instruments(self) -> dict[str, tuple[str, str]]:
        """Every instrument's ISIN and price currency (GBX, GBP, USD...) by its ticker, asked for
        once: Trading 212 lets this long list be read once in 50 seconds."""
        if not self._names:
            answer = self._get(T212_PATHS[3])
            self._names = _read(
                T212_PATHS[3],
                lambda: {row["ticker"]: (row["isin"], row["currencyCode"]) for row in answer},
            )
        return self._names

    def pending_kinds(self) -> Counter[str]:
        """How many pending orders there are of each type and side, once every stop is read."""
        answer = self._get(T212_PATHS[4])
        _read(T212_PATHS[4], partial(_stops, answer))
        return Counter(f"{row['type']} {'sell' if _sells(row) else 'buy'}" for row in answer)

    def stops(self) -> tuple[Stop, ...]:
        """Every pending order that sells at a stop."""
        answer = self._get(T212_PATHS[4])
        return _read(T212_PATHS[4], partial(_stops, answer))


def _stops(answer: Any) -> tuple[Stop, ...]:
    return tuple(
        Stop(row["ticker"], abs(Decimal(str(row["quantity"]))), _positive(row["stopPrice"]))
        for row in answer
        if PENDING_KINDS[row["type"]] and _sells(row)
    )


def _when(text: str) -> datetime:
    """A moment Trading 212 gives, refused when it names no time zone."""
    when = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if when.tzinfo is None:
        raise ValueError("a moment dated in no time zone")
    return when


def _sells(row: Mapping[str, Any]) -> bool:
    """An order sells when it says so, or, where no side is given, by a quantity under zero."""
    side = row.get("side")
    return side == "SELL" if side else Decimal(str(row["quantity"])) < 0


def _positive(price: Any) -> Decimal:
    level = Decimal(str(price))
    if level <= 0:
        raise ValueError(f"a stop at {level}")
    return level


def _page(answer: Mapping[str, Any]) -> list[Fill]:
    return [_fill(row) for row in answer["items"]]


def _fill(row: Mapping[str, Any]) -> Fill:
    return Fill(
        row["ticker"],
        Decimal(str(row["filledQuantity"])),
        Decimal(str(row["fillPrice"])),
        str(row["status"]),
        _when(row["dateExecuted"]),
    )


def _read(path: str, build: Callable[[], Read]) -> Read:
    try:
        return build()
    except (KeyError, TypeError, ValueError, ArithmeticError) as error:
        raise Refused(
            f"Trading 212: {path} answered what the desk cannot read ({error!r})"
        ) from None
