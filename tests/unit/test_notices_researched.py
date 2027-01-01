"""notices - a published notice on a line the desk researches and does not own reaches him too, as
researched, through London's own round; one on a line nobody knows raises nothing (BIC-11)."""

from __future__ import annotations

from pathlib import Path

from test_day_send_closing_line import HEAD, _morning, _named, _round

LISTED = (
    f"{HEAD}CMOD,issuer closure,2027-01-29,the issuer's notice\n"
    "AI3,compulsory redemption,2027-02-12,the exchange's notice\n"
    "NOSUCH,issuer closure,2027-01-29,a line nobody knows\n"
)


def test_notices_name_a_researched_line_being_closed_once_a_day_as_researched(
    tmp_path: Path,
) -> None:
    root = tmp_path / "desk"
    moved, desk, broker = _morning(root, LISTED)
    said = "\n".join(_named(root))
    owned = "LIFECYCLE CMOD (held): issuer closure on 2027-01-29, per the issuer's notice"
    assert said.count(owned) == 1, said
    words = "LIFECYCLE AI3 (researched): compulsory redemption on 2027-02-12, per the exchange's"
    assert said.count(words) == 1, f"a researched line being redeemed alerts nobody: {said}"
    assert "AI3 (held)" not in said and "CMOD (researched)" not in said, said
    assert "NOSUCH" not in said, "no line of the desk's"
    assert moved["SGLN"] > 0 and moved["VUAG"] < 0, "a notice on another line stops no trade"
    _round(desk, broker)
    assert "\n".join(_named(root)) == said, "once a day, not once a round"
