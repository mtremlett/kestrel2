from __future__ import annotations

from datetime import date


def test_a_past_days_share_list_reads_no_later_price_and_keeps_a_company_that_later_died() -> None:
    from lab.share_universe import on_day

    days = [date(2020, 1, d) for d in (2, 3, 6, 7, 8)]
    traded = {"ALIVE": days, "DIED": days[:3], "LATE": days[3:]}
    members = ("ALIVE", "DIED", "GONE", "LATE")
    cut = {s: [d for d in ds if d <= days[2]] for s, ds in traded.items()}
    whole = on_day(members, traded, days[2])
    assert whole == on_day(members, cut, days[2])
    assert whole.held == ("ALIVE", "DIED")
    assert whole.missing == ("GONE", "LATE")
    after = on_day(members, traded, days[4])
    assert after.held == ("ALIVE", "LATE")
    assert after.missing == ("DIED", "GONE")
