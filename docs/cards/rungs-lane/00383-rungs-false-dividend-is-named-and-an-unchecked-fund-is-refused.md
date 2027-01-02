- [ ] **URGENT A false dividend is named, and a fund whose dividends cannot be checked is refused and says so** Root-blocker row RB-1339, fault 6 of the fresh check. Called by: lab.judge_rung_command, at the board's one door to true moves.
  Why: prices with dividends in are set against prices as traded one day at a time, and any payout up to a tenth in a day is believed, every day. A fund with no prices as traded is passed in silence.
  Must be true: a New York fund is refused by name, with the day and why, when over any 252 sessions its closes with dividends gain on its closes as traded by more than a fifth; or when steps of 0.2% or less, too small and too many to be payouts, add up to more than 5% there. One with no closes as traded is refused as not checked. Today's one-day limit stays beside these.
  Where the two limits come from: read on 2 January to the seal, of the 43 New York funds the board and the rows name, the most one truly paid in a year is 16.8% (JNK, 2009), the most its small steps made is 2.3% (BIL), and none lacks its closes as traded. So no fund held is refused today.
  Left alone: a London fund, whose dividends come from the London rule and are checked there; every mark and band.
  Seen failing: 2 January 2027, on main at 6d8efa1d1, planted prices: a series that gains 13% a year with no dividend behind it, a false 9% each quarter, and closes that double with none as traded to set beside them: nothing was said of any.
  Done when: the named test plants the three and finds each refused by name through the board's rung, and a fund that pays 1.4% a month let through. What still gets by, a false gain under both limits, is said in the code.
  For the builder: the title starts with feat. The closing card puts the breach on the nightly list.
  {id: rungs-false-dividend-is-named-and-an-unchecked-fund-is-refused; outcome: ag; goal: AG; files: lab/judge_rung_command.py, tests/unit/test_lab_judge_rung_command_payouts.py; evidence: his-2027-01-01; check: tests/unit/test_lab_judge_rung_command_payouts.py::test_a_false_dividend_is_named_and_a_fund_not_checked_is_refused;
      row: RB-1339;
      priority: urgent;
      risk: guard;
      size: M;
      model: opus}
