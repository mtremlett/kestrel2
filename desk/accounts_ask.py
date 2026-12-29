"""accounts_ask - EACH COMPANY'S FILINGS AS REPORTED TO THE REGULATOR, asked of the free service
the desk already lists (RB-1087), by the regulator's company number. One page a company holds its
yearly and quarterly filings. A company not given is named; told to slow down, nothing more is
asked. The key goes into the address and into no word: a failure is told by its kind alone."""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from http.client import HTTPException
from urllib.error import HTTPError

from desk.accounts_store import Ask

FILINGS = "https://finnhub.io/api/v1/stock/financials-reported"
FILING_KINDS = ("annual", "quarterly")
ASK_PAUSE = 1.0  # seconds before every ask but the first
SLOW_DOWN = 429


def _page(company: int, get: Callable[[str], bytes]) -> bytes:
    """One company's two kinds of filing in one page, under the service's symbol: a LookupError
    when it has neither, a ValueError when an answer's filings are another company's."""
    filings: list[object] = []
    symbol = ""
    for kind in FILING_KINDS:
        body = json.loads(get(f"cik={company}&freq={kind}"))
        if body["data"]:
            if int(body["cik"]) != company:
                raise ValueError("another company's filings")
            symbol = str(body.get("symbol", ""))
            filings += body["data"]
    if not filings:
        raise LookupError
    return json.dumps({"cik": company, "symbol": symbol, "data": filings}).encode()


def asker(key: str, fetch: Callable[[str], bytes], sleep: Callable[[float], None]) -> Ask:
    """The store's asker, over a fetch of one address and a pause."""

    def ask(companies: Sequence[int]) -> tuple[dict[int, bytes], tuple[str, ...]]:
        pages: dict[int, bytes] = {}
        faults: list[str] = []
        asked: list[str] = []

        def get(query: str) -> bytes:
            if asked:
                sleep(ASK_PAUSE)
            asked.append(query)
            return fetch(f"{FILINGS}?{query}&token={key}")

        for place, company in enumerate(companies):
            try:
                pages[company] = _page(company, get)
            except HTTPError as refusal:
                if refusal.code != SLOW_DOWN:
                    faults.append(f"company {company}: refused with status {refusal.code}")
                    continue
                left = ", ".join(str(one) for one in companies[place + 1 :]) or "none"
                faults.append(f"company {company}: told to slow down; not asked either: {left}")
                break
            except (OSError, HTTPException, ValueError, LookupError, TypeError) as error:
                faults.append(f"company {company}: no filing came back ({type(error).__name__})")
        return pages, tuple(faults)

    return ask
