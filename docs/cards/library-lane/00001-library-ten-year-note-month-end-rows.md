- [x] **IEF bought four, five or six trading days before the month's last and sold on the last becomes three ladder rows** Part of RB-1267 (root-blocker row 1267), his order O949. It can start now: every shared piece is on main. Called by: lab.card_rows
  Must be true: Kaufman's rule for ten-year rates, page 464 of the PDF: "buy on the close 4 to 6 trading days before the end of the month. Exit on the close of the last day of the month." The sheet counts the days before the month's last trading day. He gives a range, so each of the three is a row of its own and one counted try; none is picked after the fact. Every month, long or cash, both trades at the close, no stop, no filter. Ours: IEF for his note and its futures. IEF is held daily from 30 July 2002 to 31 December 2026. Near kin on main: g2389, bought three days before.
  The sheet kaufman/kaufman_month_end_bonds.toml, its digest f6fdbd9ae97bb588d91ad6cc2d17f1e88ef27776a59f22634c63b8dd2eb373ef, read against its page on 1 Jan 2027 and found faithful. It is outside this repository, so all a builder needs is here. The window part on main says it all, anchored at the month's end: from -5, -6 and -7, each to -1.
  The row lands now with its known-answer case. Its ladder answer comes once the hold of his order O953 on ladder runs is lifted, which no builder lifts or works round, and a seat has recorded the second reading and frozen the row: the walk of EPON asks the board only for frozen rows. The strategy is done at that answer, read from the kept judge record. The builder starts no ladder run, reads no result, and changes no rung, mark or ladder rule.
  Seen failing: 1 Jan 2027, on main: no row of this sheet exists, so the named test fails saying so.
  Measured on main: 0 of its rows stand at 950319328.
  Done when: the test works these by hand: August 2026 with closes of 100 on the 17th and one more each session: bought on the 25th at 106, the 24th at 105 or the 21st at 104, sold on the 31st at 110. November 2026, Thanksgiving not counted: bought on the 23rd, 20th or 19th, sold on the 30th.
  {id: library-ten-year-note-month-end-rows; outcome: ag; goal: AG; files: lab/cards/kaufman_month_end_bonds_4.toml, lab/cards/kaufman_month_end_bonds_5.toml, lab/cards/kaufman_month_end_bonds_6.toml, tests/unit/test_lab_row_library_month_end_bonds.py; evidence: his-2027-01-01; check: tests/unit/test_lab_row_library_month_end_bonds.py::test_ief_is_bought_four_to_six_days_before_the_months_last_and_sold_on_it;
      row: RB-1267;
      priority: normal;
      risk: code;
      size: S;
      model: sonnet}
