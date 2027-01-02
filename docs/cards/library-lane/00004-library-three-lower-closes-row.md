- [x] **SPY bought at its third lower close in a row over its 100-day average and sold two closes later becomes a ladder row** Part of RB-1267, his order O949; the plan page's order of work, item 4, library rows, coded and unit-tested only. It can start now: every shared piece is on main. Called by: lab.card_rows
  Must be true: Kaufman's three-day trade, page 748 of the PDF: "Buy on the third lower close. Exit on the close after 2 days." and "Only take trades in the direction of the 100-day moving average." Both trades at the close, long or cash, no other stop. SPY is the book's own market. Ours, and the row says so: in the average's direction is read as a close over it, his short side is never taken, and prices have dividends in. A longer fall buys once. One setting, one counted try. Near kin on main: g601, three lower highs and lows.
  The sheet kaufman/kaufman_three_day_trade.toml, its digest 532d661bb87b2b7f9e5464981e7e14cb0e6deaf6e169d25cd3ac6eb6ecc456a5, read against its page on 2 Jan 2027 and found faithful. It is outside this repository, so all a builder needs is here. Parts on main: down_closes_reach with n 3, no_exit, time_stop with n 2, close_above_average with n 100. Tried that way on 2 Jan, the named test passes.
  The row lands with its known-answer cases. Its ladder answer waits for the hold of O953 to be lifted and a seat to freeze the row. The builder starts no ladder run, reads no result, and changes no rung, mark or ladder rule.
  Seen failing: 2 Jan 2027, on main: no row of this sheet exists, so the named test fails saying so.
  Measured on main: 0 of its rows stand at b4562181b.
  Done when: the test works these by hand: over the average, closes of 110, 109, 108 and 107 buy at 107 and sell two closes later; a fall that goes on buys once; an equal close starts the count again; under the average, or with 99 days known, nothing is bought.
  {id: library-three-lower-closes-row; outcome: ag; goal: AG; files: lab/cards/kaufman_three_day_trade.toml, tests/unit/test_lab_row_library_three_lower_closes.py; evidence: his-2027-01-01; check: tests/unit/test_lab_row_library_three_lower_closes.py::test_spy_is_bought_at_the_third_lower_close_over_its_average_and_sold_two_days_on;
      row: RB-1267;
      priority: normal;
      risk: code;
      size: S;
      model: sonnet}
