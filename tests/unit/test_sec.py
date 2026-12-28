"""Contract of desk/sec: the contact goes to the SEC's two sites alone, and into no error."""

from __future__ import annotations

import traceback
from pathlib import Path
from typing import Any, cast

import pytest

from desk import sec
from desk.sec import Refused, Site

CONTACT = "someone@example.com"


class Wire:
    """A pretend connection that keeps what it was sent, and answers or fails as told."""

    sent: list[tuple[str, str, str, dict[str, str]]] = []
    status = 200
    error: Exception | None = None

    def __init__(self, host: str, timeout: int) -> None:
        self.host, self.timeout = host, timeout

    def request(self, verb: str, path: str, headers: dict[str, str]) -> None:
        self.sent.append((verb, self.host, path, headers))
        if self.error:
            raise self.error

    def getresponse(self) -> Wire:
        return self

    def getheader(self, name: str) -> str:
        return f"https://elsewhere.example.com/?{name}"

    def read(self) -> bytes:
        return b"page " + CONTACT.encode() if self.status != 200 else b"page"

    def close(self) -> None:
        """Nothing is held open."""


@pytest.fixture
def wire(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> type[Wire]:
    """The pretend wire in place of the real one, and a made-up address in the data folder."""
    (tmp_path / sec.CONTACT_FILE).write_text(CONTACT + "\n", encoding="utf-8")
    monkeypatch.setattr(Wire, "sent", [])
    monkeypatch.setattr(sec, "HTTPSConnection", Wire)
    monkeypatch.setattr(sec, "PAUSE", 0)
    return Wire


def test_the_contact_goes_to_the_two_sites_and_no_other(wire: type[Wire], tmp_path: Path) -> None:
    for site in Site:
        assert sec.ask(site, "/x", tmp_path) == b"page"
    agent = {"User-Agent": f"research-desk {CONTACT}"}
    assert wire.sent == [
        ("GET", "data.sec.gov", "/x", agent),
        ("GET", "www.sec.gov", "/x", agent),
    ]
    wire.sent.clear()
    for other in ("example.com", "data.sec.gov", "old.sec.gov", "www.sec.gov.example.com"):
        with pytest.raises(Refused):
            sec.ask(cast(Any, other), "/x", tmp_path)
    for path in ("x", "//a b", "/a\r\nHost: example.com", ""):
        with pytest.raises(Refused):
            sec.ask(Site.DATA, path, tmp_path)
    assert wire.sent == []


def test_a_path_the_robots_file_closes_is_never_asked(wire: type[Wire], tmp_path: Path) -> None:
    closed = (
        "/cgi-bin", "/cgi-bin/browse-edgar?action=getcompany", "/CGI-BIN/x", "//cgi-bin/x",
        "/files/../cgi-bin/x", "/./cgi-bin", "/%63gi-bin/x", "/%2563gi-bin/x",
        "/files/%2e%2e/cgi-bin",
        "/files/%3F/../../cgi-bin/x", "/files%2F..%2Fcgi-bin/x", "/files\\..\\cgi-bin/x",
        "/search", "/search/", "/search?q=x", "/search%3Fq=x", "/node/1", "/user/login",
        "/index.php/search/x", "/en/media/oembed", "/Archives/edgar/VPRR/bin/x", "/video/live",
    )  # fmt: skip
    for path in closed:
        with pytest.raises(Refused, match="robots file closes"):
            sec.ask(Site.FILES, path, tmp_path)
    assert wire.sent == []
    for path in (
        "/files/company_tickers.json",
        "/Archives/edgar/data/320193/",
        "/search-filings",
        "/files/x?next=/cgi-bin",
    ):
        assert sec.ask(Site.FILES, path, tmp_path) == b"page"
    assert sec.ask(Site.DATA, "/submissions/CIK0000320193.json", tmp_path) == b"page"


@pytest.mark.parametrize("words", [None, "", " \n", "no address", "a@example.com\nX: b"])
def test_with_no_address_nothing_is_asked(
    wire: type[Wire], tmp_path: Path, words: str | None
) -> None:
    (tmp_path / sec.CONTACT_FILE).unlink()
    if words is not None:
        (tmp_path / sec.CONTACT_FILE).write_text(words, encoding="utf-8")
    with pytest.raises(Refused, match=r"sec-contact\.txt"):
        sec.ask(Site.DATA, "/x", tmp_path)
    assert wire.sent == []


@pytest.mark.parametrize("status", [301, 302, 307, 308])
def test_a_redirect_is_never_followed(
    wire: type[Wire], tmp_path: Path, monkeypatch: pytest.MonkeyPatch, status: int
) -> None:
    monkeypatch.setattr(wire, "status", status)
    with pytest.raises(Refused, match=str(status)):
        sec.ask(Site.FILES, "/x", tmp_path)
    assert [host for _, host, _, _ in wire.sent] == ["www.sec.gov"]


@pytest.mark.parametrize(
    ("status", "error"),
    [(403, None), (200, OSError(CONTACT)), (200, ValueError(f"Invalid header value {CONTACT}"))],
)
def test_no_error_carries_the_address(
    wire: type[Wire],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    status: int,
    error: Exception | None,
) -> None:
    monkeypatch.setattr(wire, "status", status)
    monkeypatch.setattr(wire, "error", error)
    with pytest.raises(Refused) as told:
        sec.ask(Site.DATA, "/x", tmp_path)
    assert CONTACT not in "".join(traceback.format_exception(told.value))
