"""The regulator's free file of each company, asked slowly and under a plain name."""

from collections.abc import Callable
from urllib.error import HTTPError
from urllib.request import Request

from desk import accounts_fetch


def _door(refusals: dict[int, int], asked: list[Request]) -> Callable[[Request], bytes]:
    """A pretend door: each company's bytes are its number, or the refusal planted for it."""

    def get(request: Request) -> bytes:
        asked.append(request)
        company = int(request.full_url.rpartition("CIK")[2].removesuffix(".json"))
        if company in refusals:
            raise HTTPError(request.full_url, refusals[company], "no", {}, None)  # type: ignore[arg-type]
        return str(company).encode()

    return get


def test_each_company_is_asked_once_under_a_plain_name_and_a_shut_door_is_not_asked_again() -> None:
    """At most ten a second, no address or key told, one missing file named, a refusal ends it."""
    asked: list[Request] = []
    waits: list[float] = []
    got, said = accounts_fetch.fetch((320193, 5, 7), _door({5: 404}, asked), waits.append)
    assert got == {320193: b"320193", 7: b"7"}
    assert len(said) == 1 and "5" in said[0] and "404" in said[0]
    first = "https://data.sec.gov/api/xbrl/companyfacts/CIK0000320193.json"
    assert asked[0].full_url == first and len(asked) == 3
    assert len(waits) == 2 and min(waits) >= 0.1
    for request in asked:
        name = request.get_header("User-agent") or ""
        assert name.startswith("research-desk/") and "@" not in name
        assert set(request.headers) == {"User-agent"}
    for shut in (403, 429):
        asked.clear()
        got, said = accounts_fetch.fetch((1, 2, 3), _door({2: shut}, asked), waits.append)
        assert got == {1: b"1"} and len(asked) == 2
        assert str(shut) in said[-1] and "3" in said[-1]
