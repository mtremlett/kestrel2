- [ ] **A row whose rule seldom fires is asked over more years before its test calls it dead** Part of RB-916. The test every ladder row passes asks that the row trades at least once on two and a half made-up years. A rule that fires about once a year may not, so a sound row is refused.
  Must be true: a row that holds nothing on the two and a half years is asked again on made-up days that begin in 2016, by the same draws. One that holds nothing there is refused as today. Every other part of that test is asked as it is now, on the days the row was judged on: no holding moves when later days are added, and none is ever over the account.
  Seen failing: 2 January 2027, on main at 0aef068b3, by test: a made-up row that fires once, in 2018, is refused. The row of the page on failed highs and lows, built on 1 January, is refused the same way: nought days held from 2024, eight from 2016.
  Done when: the named test passes a row that fires often and one that fires in 2018, and still refuses one that never does; every row on main passes as before.
  For the builder: the title starts with test. The longer days are asked only of a row that held nothing, so the rest take no longer.
  {id: grid-card-rows-own-test-waits-longer-for-a-rare-rule; outcome: ag; goal: AG; files: tests/unit/test_lab_card_rows.py, tests/unit/test_lab_card_rows_rare.py; evidence: records-2027-01-02; check: tests/unit/test_lab_card_rows_rare.py::test_a_rule_that_fires_once_in_ten_years_passes_and_one_that_never_does_is_refused;
      row: RB-916;
      priority: normal;
      risk: code;
      size: S;
      model: sonnet}
