- [x] **SPY held while the month ends over the average of its last ten month ends, Faber's rule on its author's own market, becomes a ladder row** Part of RB-1159: a published rule judged on its own market and not on the ten-fund mix. RSI-2 and the Double 7 have such a row and Faber's has none; the row we hold spreads it over five funds. It can start now: every shared piece it needs is on main. The page is outside this repository, so all a builder needs is here. Called by: lab.card_rows
  Must be true: at each month end SPY's close is set against the plain mean of its last ten month-end closes, that month's in. Over it, the whole account holds SPY from the next open; under it, all is sold at the next open and waits as cash. A close level with the mean changes nothing. No stop, and nothing between month ends. The signal reads the price as traded; gains hold dividends.
  The row's own words say what is ours: SPY for the index, the next open where the published test trades the month-end close, cash earning nothing where his earned bills, and the month just ended counted in the ten. They say it is close kin to our five-fund form, so one more try. The page is a restatement, Faber's paper not opened, so no figure of his is told as proven. No result is read, no mark, rate or rung moves, and a seat freezes the row later.
  The page trend/T2-21-faber-10-month-average-sp500.md, its digest fee4f591e20b6a0523872337c9633ac52c520dc62ce7c9d7b839178a55ff8454.
  Seen failing: 29 Dec 2026, on main no row holds this page.
  Measured on main: 0 rows of this page at c65bd8b78.
  Done when: the test runs the page's own months, held after months 11 to 15 and out after 16, then a level start, nine month ends, a buy at the tenth and a level close while held. The row's own cases fail with nine or eleven months, seen on a trial copy.
  {id: rungs-faber-ten-month-average-on-spy-alone-row; outcome: ag; goal: AG; files: lab/cards/T2-21.toml, tests/unit/test_lab_row_ten_month.py; evidence: his-2026-12-29; check: tests/unit/test_lab_row_ten_month.py::test_spy_is_held_whole_while_a_month_ends_over_the_mean_of_its_last_ten;
      row: RB-1159;
      priority: normal;
      risk: code;
      size: S;
      model: sonnet}
