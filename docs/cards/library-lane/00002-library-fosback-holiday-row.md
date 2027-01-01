- [ ] **SPY bought at the second close before a holiday and sold at the last becomes a ladder row** Part of RB-1267 (root-blocker row 1267), his order O949. It can start now: every shared piece is on main. Called by: lab.card_rows
  Must be true: Fosback's rule as Kaufman tells it, page 461 of the PDF: "buying two days prior to a major holiday and exiting on the day prior to the holiday." Both trades at the close, long or cash, no stop, no filter. Ours, and the row says so: SPY for his US shares, and the holidays, for the page lists none: each day New York shuts for a named one, Good Friday apart, which the shared list of holidays leaves out. SPY is held daily from 29 January 1993 to 31 December 2026. One setting, one counted try; Kaeppel's earlier purchase on the same page is another rule and would be one more.
  The sheet kaufman/kaufman_holiday_fosback.toml, its digest 16fcb786c2109d02c1d060196733e6ec75aed1fc84154cb58cda11cec5610261, read against its page on 1 Jan 2027 and found faithful. It is outside this repository, so all a builder needs is here. The window part on main says it all, anchored at the US holidays, from -2 to -1.
  The row lands now with its known-answer case. Its ladder answer comes once the hold of his order O953 on ladder runs is lifted, which no builder lifts or works round, and a seat has recorded the second reading and frozen the row: the walk of EPON asks the board only for frozen rows. The strategy is done at that answer, read from the kept judge record. The builder starts no ladder run, reads no result, and changes no rung, mark or ladder rule.
  Seen failing: 1 Jan 2027, on main: no row of this sheet exists, so the named test fails saying so.
  Measured on main: 0 of its rows stand at 950319328.
  Done when: the test works these by hand: closes of 100 on 16 November 2026 and one more each session: bought on the 24th at 106, sold on the 25th at 107. Independence Day 2026, kept on Friday the 3rd: 1 to 2 July. Christmas and New Year: 23 to 24 and 30 to 31 December, two trades. Round Good Friday 2026: none.
  {id: library-fosback-holiday-row; outcome: ag; goal: AG; files: lab/cards/kaufman_holiday_fosback.toml, tests/unit/test_lab_row_library_holiday.py; evidence: his-2027-01-01; check: tests/unit/test_lab_row_library_holiday.py::test_spy_is_bought_two_days_before_a_holiday_and_sold_the_day_before_it;
      row: RB-1267;
      priority: normal;
      risk: code;
      size: S;
      model: sonnet}
