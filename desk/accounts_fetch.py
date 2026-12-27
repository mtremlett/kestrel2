"""The regulator's free file of each company, asked slowly and under a plain name."""

from collections.abc import Callable
from urllib.error import HTTPError
from urllib.request import Request

_ADDRESS = "https://data.sec.gov/api/xbrl/companyfacts/CIK{number:010d}.json"
_NAME = "research-desk/1.0"
_GAP = 0.1
_SHUT = (403, 429)
_MISSING = 404


def _ask(number: int) -> Request:
    """The one ask for a company's file: the plain client name alone."""
    return Request(_ADDRESS.format(number=number), headers={"User-Agent": _NAME})  # noqa: S310


def fetch(
    numbers: tuple[int, ...],
    door: Callable[[Request], bytes],
    wait: Callable[[float], None],
) -> tuple[dict[int, bytes], list[str]]:
    """Each company's file once, at most ten a second; what was not got is said in words.

    A missing file is named and the rest go on; a refusal of the client or its pace stops
    the asking and names every company left. Any other failure is raised.
    """
    got: dict[int, bytes] = {}
    said: list[str] = []
    for index, number in enumerate(numbers):
        if index:
            wait(_GAP)
        try:
            got[number] = door(_ask(number))
        except HTTPError as refusal:
            if refusal.code == _MISSING:
                said.append(f"company {number}: no file (HTTP {refusal.code})")
                continue
            if refusal.code not in _SHUT:
                raise
            left = ", ".join(str(n) for n in numbers[index:])
            said.append(f"refused with HTTP {refusal.code}; stopped, not asked: {left}")
            break
    return got, said
