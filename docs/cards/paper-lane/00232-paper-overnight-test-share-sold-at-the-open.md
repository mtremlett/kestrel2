- [ ] **An intraday test share left over from an earlier day is sold as soon as its market is open** Part of RB-1125. Must be true: a day-trading test share that missed its sale before the close is sold at the first step of the next open session, not held until that day's close. Seen failing: read on main 31 Dec, such a share is owed a sale only in the last ten minutes before a close, so a desk down in those minutes holds it overnight and through the whole next day. Done when: the named test shows a share bought the day before owed a sale in the morning, and one bought today not owed one. goal: FL
  {id: paper-overnight-test-share-sold-at-the-open; outcome: fl; goal: FL; files: desk/running_parts.py, tests/unit/test_running_soak_overnight.py; evidence: his-2026-12-28; check: tests/unit/test_running_soak_overnight.py::test_a_test_share_held_from_an_earlier_day_is_owed_its_sale_once_the_market_is_open;
      row: RB-1125;
      priority: normal;
      risk: money;
      size: S;
      model: sonnet}
