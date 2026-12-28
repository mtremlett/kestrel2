"""sec - THE ONE READER OF THE SEC'S FREE FILES. The SEC lets a program read its two sites when
the program names a contact. The operator gave an address for that and nothing else, so it goes
in the User-Agent to those two sites, `Site`, and to no other place: it is read from its file in
the data folder at the moment of asking, and is never kept, logged or put in an error. With no
address in the file nothing is asked. No redirect is followed, wherever it points,
and no path that a site's robots file closes to programs is asked for."""

from __future__ import annotations

import os
import re
import sys
from enum import Enum
from http.client import HTTPException, HTTPSConnection
from pathlib import Path
from posixpath import normpath
from time import sleep
from urllib.parse import unquote

CONTACT_FILE = "sec-contact.txt"  #: one line in the data folder, never in this public repository
PAUSE = 0.5  #: seconds before each question: 2 a second, where the SEC allows 10


class Site(Enum):
    """The two sites that are given the contact, and the only ones."""

    DATA = "data.sec.gov"
    FILES = "www.sec.gov"


#: what each site's robots file closes to every program, read 28 Dec 2026, in lower case.
#: data.sec.gov has no such file (404). Its few exceptions, pictures and styles, stay closed here.
CLOSED: dict[Site, tuple[str, ...]] = {
    Site.DATA: (),
    Site.FILES: (
        "/core/", "/profiles/", "/readme.md", "/composer/metapackage/readme.txt",
        "/composer/plugin/", "/composer/template/readme.txt", "/modules/readme.txt",
        "/sites/readme.txt", "/themes/readme.txt", "/admin/", "/comment/reply/", "/filter/tips",
        "/node", "/search/", "/user/register", "/user/password", "/user/login", "/user/logout",
        "/media/oembed", "/index.php/", "/archives/bin", "/archives/etc", "/archives/usr",
        "/cgi-bin", "/bin", "/archives/edgar/vprr/xxxx", "/archives/edgar/vprr/vprr_removal",
        "/archives/edgar/vprr/bin", "/nb", "/video/live",
        "/archives/edgar/data/1473971/000109181814000042/ex101002.gif",
        "/spotlight/equity-market-structure-advisory-committee.shtml",
    ),
}  # fmt: skip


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


def _closed(site: Site, path: str) -> bool:
    """Whether the site's robots file closes a path, however the path is spelt: its %-codes read
    until none is left, its dots and double slashes walked, its capitals lowered."""
    plain, before = path.partition("?")[0], ""
    while plain != before:
        plain, before = unquote(plain), plain
    walked = normpath("/" + plain.replace("\\", "/").lstrip("/")).lower()
    asked = walked.partition("?")[0] + "/"
    return asked.startswith(CLOSED[site]) or (bool(CLOSED[site]) and "/media/oembed/" in asked)


def ask(site: Site, path: str, data: Path) -> bytes:
    """One page of one of the two sites, asked with the contact, or a Refused by name."""
    if not isinstance(site, Site) or not re.fullmatch(r"/[!-~]*", path):
        raise Refused("the SEC is not asked: that is no page of its two sites")
    if _closed(site, path):
        raise Refused(f"the SEC is not asked: its robots file closes {path}")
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
