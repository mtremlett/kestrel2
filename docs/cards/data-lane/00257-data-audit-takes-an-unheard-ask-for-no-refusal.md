- [ ] **URGENT The store audit takes a broker that was not asked for no refusal, and leaves the reference series out**
  Root-blocker row RB-1181. Its fifth step: the nightly source audit goes red on a free bar with no recorded refusal of the broker's, with the adjusted copies and the reference series excluded.
  Must be true: words kept for a day that say the broker was not asked, or was not heard, are no refusal, so the day is still named. The research list's reference series and its copies with dividends in, which are the archive's by rule and never asked of the broker, are not named: a copy ends in the copies' tag, and a reference series is an index, a currency rate, a future or the dollar index by the name the archive gives it. Every share and fund is still named exactly as now.
  Seen failing: on main at acc997618 the named test finds the audit naming the reference series' days as never refused, and passing over the last session of a share whose ask never reached the broker.
  Done when: the named test passes: after a night with the gateway away, the store audit's faults are exactly the share's days from the day the rule began.
  The store audit's module is the only file to change. The tick goes in this same change, with a short entry in the lane's notes.
  {id: data-audit-takes-an-unheard-ask-for-no-refusal; outcome: fl; goal: FL; files: desk/audit.py, tests/unit/test_audit_unheard_is_no_refusal.py; evidence: records-2026-12-30; check: tests/unit/test_audit_unheard_is_no_refusal.py::test_only_a_shares_days_after_a_gateway_that_was_away_are_named_by_the_store_audit;
      row: RB-1181;
      priority: urgent;
      risk: code;
      size: S;
      model: opus}
