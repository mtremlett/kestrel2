"""sec - THE ONE READER OF THE SEC'S FREE FILES. The SEC lets a program read its two sites when
the program names a contact. The operator gave an address for that and nothing else, so it goes
in the User-Agent to those two sites, `Site`, and to no other place: it is read from its file in
the data folder at the moment of asking, and is never kept, logged or put in an error. With no
address in the file nothing is asked. No redirect is followed, wherever it points."""

from __future__ import annotations

import os
import re
import sys
from enum import Enum
from http.client import HTTPException, HTTPSConnection
from pathlib import Path
from time import sleep

CONTACT_FILE = "sec-contact.txt"  #: one line in the data folder, never in this public repository
PAUSE = 0.5  #: seconds before each question: 2 a second, where the SEC allows 10


class Site(Enum):
    """The two sites that are given the contact, and the only ones."""

    DATA = "data.sec.gov"
    FILES = "www.sec.gov"


class Refused(Exception):
    """The SEC was not asked, was not reached, or did not answer with a page."""


def _contact(data: Path) -> str:
    """The address in the operator's file, or a Refused naming the file and never its words."""
    try:
        said = (data / CONTACT_FILE).read_text(encoding="utf-8").strip()  # bounded: one line
    except (OSError, ValueError):
        said = ""
    if not re.fullmatch(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", said, re.ASCII):
        raise Refused(f"the SEC is not asked: {CONTACT_FILE} in the data folder holds no address")
    return said


def ask(site: Site, path: str, data: Path) -> bytes:
    """One page of one of the two sites, asked with the contact, or a Refused by name."""
    if not isinstance(site, Site) or not re.fullmatch(r"/[!-~]*", path):
        raise Refused("the SEC is not asked: that is no page of its two sites")
    headers = {"User-Agent": f"research-desk {_contact(data)}"}
    sleep(PAUSE)
    link = HTTPSConnection(site.value, timeout=30)  # seconds
    body, came = b"", ""
    try:
        link.request("GET", path, headers=headers)
        answer = link.getresponse()
        body, came = answer.read(), str(answer.status)  # bounded: one page of the site
    except (OSError, HTTPException, ValueError) as error:
        came = type(error).__name__  # its words may hold what was sent
    finally:
        link.close()
    if came != "200":
        raise Refused(f"the SEC's {site.name} site gave {came} to {path}")
    return body


if __name__ == "__main__":
    page = ask(Site[sys.argv[1]], sys.argv[2], Path(os.environ["KESTREL2_DATA"]))
    sys.stdout.write(f"{len(page)} bytes\n")
