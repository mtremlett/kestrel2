- [ ] **SPY bought over its forty days' high and sold under its twenty days' low becomes a ladder row** Part of RB-1267 (root-blocker row 1267), his order O949. It can start now: every shared piece is on main. Called by: lab.card_rows
  Must be true: Donchian's rule as Kaufman prints it, page 331 of the PDF: "Buy when today's high > high of the past 40 days" and "Exit longs when today's low < low of the past 20 days", today left out of both. A high or low that only meets the old one does nothing. Ours, and the row says so: SPY, for the page names no market; the next open, where he trades inside the day; long or cash, his short side never taken. No stop but the exit. Prices as traded. SPY is held daily from 29 January 1993 to 31 December 2026. One setting, one counted try. Near kin on main: the Turtle row T4-2 on SPY, 55 days in and a stop of two N.
  The sheet kaufman/kaufman_donchian_20_40.toml, its digest d69e43625f56a5ac39cac5c1c1eb2f147cf84bb4508bee481d94291d625b59db, read against its page on 1 Jan 2027 and found faithful. It is outside this repository, so all a builder needs is here. Parts on main: high_over_days with n 40, low_under_days with n 20, no_stop, no_filter. The row's own cases must fail with 39 or 41, and with 19 or 21.
  After it lands: no job judges it yet. The nightly walk of EPON asks the board only for rows marked as frozen, so a seat first records the second reading and freezes it. The strategy is done at its ladder answer, read from the kept judge record, not at this row. The builder starts no ladder run and reads no result.
  Seen failing: 1 Jan 2027, on main: no row of this sheet exists, so the named test fails saying so.
  Measured on main: 0 of its rows stand at 950319328.
  Done when: the test works these by hand: forty days of high 101 and low 99, then a high of 101.01: bought next day, day 42, at its open of 102. Day 43's low of 98.99 sells on day 44 at its open of 97. After 39 days: nothing. A high of 105 forty days back stops a purchase at 103, and forty-one days back does not. A low of 98 twenty-one days back is forgotten, and twenty days back it is not.
  {id: library-donchian-forty-day-breakout-row; outcome: ag; goal: AG; files: lab/cards/kaufman_donchian_20_40.toml, tests/unit/test_lab_row_library_donchian.py; evidence: his-2027-01-01; check: tests/unit/test_lab_row_library_donchian.py::test_spy_is_bought_over_the_forty_days_high_and_sold_under_the_twenty_days_low;
      row: RB-1267;
      priority: normal;
      risk: code;
      size: S;
      model: sonnet}
