"""THE SEC'S ONE DOOR. The operator's contact address goes to the SEC alone (28 Dec 2026), so one
file, desk/sec.py, names its two sites, and that file sends one form of message."""

from __future__ import annotations

import ast
import re

from test_guards import CHANGES, ROOT, SEC_READER, SOURCES, WAYS_OUT, _product

SEC_ONLY = re.compile(r"\bsec\.gov\b|sec-contact|\bCONTACT_FILE\b|\b_contact\b"
                      r"|desk\.sec import (?!(?:Refused|Site|ask)\b)"
                      r"|\bSite\s*(?:\.\w+|\[[^\]]*\]|\([^)]*\))"
                      r"\s*\.(?:value|_value_)\b")  # fmt: skip


def _sec_breach(name: str, text: str) -> str:
    """How a file goes round the SEC's one reader, or how that reader does more than its one
    message; nothing when it does neither."""
    if name != SEC_READER:
        said = SEC_ONLY.search(text)
        return f"{said.group()!r} is for {SEC_READER} alone: call its `ask`" if said else ""
    sends = [ast.unparse(n) for n in ast.walk(ast.parse(text)) if isinstance(n, ast.Call)
             and isinstance(n.func, ast.Attribute) and n.func.attr in CHANGES]  # fmt: skip
    ways = re.findall(r"^\s*(?:from|import)\s+([\w.]+)", text, re.M)
    others = [h for h in SOURCES if h in text and not SEC_ONLY.search(h)]
    right = (
        sends == ["link.request('GET', path, headers=headers)"] and ways.count("http.client") == 1
    )
    more = [w for w in ways if w.split(".")[0] in WAYS_OUT | {"urllib"}]
    alone = not others and sorted(more) == ["http.client", "urllib.parse"]
    return "" if right and alone else f"more than its one message to the SEC: {sends} {others}"


def test_the_sec_is_named_only_by_its_one_reader() -> None:
    """The operator gave a contact address for the SEC alone (28 Dec 2026, docs/DECISIONS.md), so
    desk/sec.py is the one file that names the SEC's sites, the address's file or the function
    that reads it, and it sends one form of message to no other listed site."""
    files = {p.relative_to(ROOT).as_posix(): p.read_text(encoding="utf-8") for p in _product()}
    breaches = {n: said for n, text in files.items() if (said := _sec_breach(n, text))}
    assert not breaches, f"round the SEC's one reader: {breaches}"
    reader = files[SEC_READER]
    asks = "from desk.sec import Site, ask\nask(Site.DATA, '/x', data)\n"
    sends = 'link.request("GET", path, headers=headers)'
    assert reader.count(sends) == 1
    planted = {
        "desk/x.py": [
            'A = "https://data.sec.gov/x"\n', 'A = "www.sec.gov"\n', "# see www.sec.gov\n",
            "from desk.sec import CONTACT_FILE\n", "from desk import sec\nsec._contact(data)\n",
            'A = data / "sec-contact.txt"\n', "from desk.sec import HTTPSConnection\n",
            asks + "urlopen(Site.DATA.value)\n", asks + "h = Site['FILES'].value\n",
        ],
        SEC_READER: [
            reader + 'A = "https://www.cftc.gov/x"\n', reader + "import socket\n",
            reader + "from urllib import request\n", reader + "import http.server\n",
            reader + "from urllib.request import urlopen\n", reader + sends,
            reader.replace(sends, 'link.request("POST", path, headers=headers)'),
            reader.replace(sends, 'link.request("GET", path, form, headers)'),
            reader.replace(sends, "link.putrequest(verb, path)"),
        ],
    }  # fmt: skip
    assert not _sec_breach("desk/x.py", asks)
    for name, texts in planted.items():
        for text in texts:
            assert _sec_breach(name, text), f"passed: {text[-90:]}"
