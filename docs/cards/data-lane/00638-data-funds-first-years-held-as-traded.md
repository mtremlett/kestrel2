- [ ] **Ten funds' first months are held as traded too, so a strategy that trades at the open can be tried on them**
  Root-blocker row RB-1331. Called by: the seat, by hand.
  Why: four strategies on main (g81, g1400, g3403 and g2013) are refused because nine sector funds are held with dividends in from 22 December 1998, and the Dow fund DIA from 20 January 1998, while their prices as traded begin on 3 January 2000 (XLK's on 21 December 1999). An opening price with dividends in is believed only beside the traded one.
  Must be true: told named funds, the command asks a free source for the days as traded from the first day held with dividends in to the first held as traded, and adds them through the one writer, which checks each on entry. A day held already is never changed. A day no source gives is named, never worked out from the other series. Without the word to write it only tells. No check or limit is changed.
  Seen failing: 2 January 2027, held prices read only: 259 days with no traded price for each of XLB, XLE, XLF, XLI, XLP, XLU, XLV and XLY, 251 for XLK, 493 for DIA. SPY and QQQ lack none.
  For the builder: the archive the other commands ask may begin in 2000; then another free source is asked, and the pull request says which. If none gives the days, the command says so and the row is answered: these four wait for a true reason.
  Done when: the named test keeps a made-up fund whose traded days begin later than its others; told to write, the missing days are in, a day the source lacks is named, those held are unchanged, and a second run adds nothing.
  {id: data-funds-first-years-held-as-traded; outcome: ag; goal: AG; files: lab/headstart_days.py, tests/unit/test_lab_headstart_days_first.py; evidence: job-library-backtest; check: tests/unit/test_lab_headstart_days_first.py::test_a_funds_missing_first_days_as_traded_are_added_or_named;
      row: RB-1331;
      priority: normal;
      risk: code;
      size: M;
      model: sonnet}
