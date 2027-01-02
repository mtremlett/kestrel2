- [ ] **SPY bought when its three day RSI is under 30, and the rip sold when it is over 70, becomes a ladder row that adds no code** Part of RB-1267, his order O949; the plan page's order of work, item 4, library rows, coded and unit-tested only. The lab's code is at its line limit, and this row needs none of it: every part is on main. It can start now. Called by: lab.card_rows
  Must be true: the first test on QuantifiedStrategies' page "Sell the rip": "When the 3-day RSI is below 30, we go long at the close. When the 3-day RSI crosses above 70, we sell the rip at the close." SPY, the three days, both levels and the fill at that day's close are the page's; the ladder's own second look at the next open stays as it is. The page's idea of selling short is no part of this row. Ours, and the row says so: the RSI is Wilder's, for the page names none; exactly 30 and exactly 70 are neither; long or cash; prices as traded; no stop but the exit. It is a near bet to the row that buys the same RSI under 20 and sells over the high of the day before; each is its own counted try. One setting, one counted try.
  The sheet QS-sell-the-rip-strategy-1, its digest 971d9615c91ea2450d5fa60740a7ea8b562cc84695d3a81f2953982ecf4f086f, read against the saved page on 2 Jan 2027: found faithful. It is in the strategy library's reversal shelf, outside this repository; all needed is here. On main: rsi_under, rsi_over, no_stop, no_filter. Nothing new is written but the row, its cases and its test. Tried that way on 2 Jan, the named test passes.
  The row lands with its known-answer cases; its ladder answer waits for the hold of O953 to lift and a seat to freeze the row. The builder starts no ladder run and changes no rung, mark or ladder rule.
  Seen failing: 2 Jan 2027, on main: no row of this sheet exists, so the named test fails saying so.
  Measured on main: 0 of its rows stand at ef7681439.
  Done when: the test works these by hand: after a flat stretch and a rise of 1, a fall to 99.5 buys nothing and a fall to 99.4 buys, which no length a day longer or shorter does; after a fall of 1, a rise to 100.5 holds and a rise to 100.6 sells.
  {id: library-sell-the-rip-row; outcome: ag; goal: AG; files: lab/cards/QS-sell-the-rip-strategy-1.toml, tests/unit/test_lab_row_library_qs_sell_the_rip.py; evidence: his-2027-01-01; check: tests/unit/test_lab_row_library_qs_sell_the_rip.py::test_spy_is_bought_with_its_three_day_rsi_under_30_and_sold_over_70;
      priority: normal;
      risk: code;
      size: S;
      model: sonnet;
      row: RB-1267}
