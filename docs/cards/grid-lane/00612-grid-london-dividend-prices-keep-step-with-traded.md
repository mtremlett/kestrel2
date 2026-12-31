- [ ] **URGENT A London fund counts as having its dividends in only when that copy keeps step with its traded prices** Part of RB-1219. URGENT: no London strategy row can be answered truly off a copy that is short of days or a hundred times out.
  Must be true: a kept London copy is answered only when it lacks at most five of the days its traded prices hold from the copy's first day on, and its latest price is within ten times of the traded price that day, so pence are never read as pounds. Otherwise the fund is refused by name with the reason and is not counted as answered. A fund that pays nothing is read from its traded prices as now.
  Seen failing: 31 Dec 2026, read on main: any copy that holds a single price is counted as having its dividends in, however far it stops short of the traded prices and whatever its size.
  Done when: the named test gives a made-up London fund a copy that stops eight days short, then one a hundred times too large, sees each refused by name, and sees a copy one day behind still answered.
  goal: AG
  {id: grid-london-dividend-prices-keep-step-with-traded; outcome: ag; goal: AG; files: lab/card_london.py, tests/unit/test_lab_card_london_in_step.py; evidence: his-2026-12-25; check: tests/unit/test_lab_card_london_in_step.py::test_a_copy_short_of_days_or_a_hundred_times_out_is_refused_by_name;
      row: RB-1219;
      priority: urgent;
      risk: code;
      size: S;
      model: haiku}
