- [ ] **Each market gets a second clean order test each day, not one** Part of RB-1115. He asked for far more order tests as the soak of the desk; today a market's first clean run ends its day, so no market is ever owed a second. goal: FL
  Must be true: on the paper account a market whose day holds one clean order test is owed another within its hours, and two clean ones end its day. A run that was not clean still leaves room to try again, so the old limit of two tries of the same order code goes. No market ever begins more than three in a day (his 18 December), the size of each order is as it was, and no run begins near a desk round.
  Seen failing: 29 December 2026, New York had no whole order test on the day of its newest order round; on main one clean run ends a market's day, so a second whole run is never begun.
  Measured on main: 1 clean run ends a market's day, at dd67f49a8.
  Done when: the named test plants a day of one clean run and finds another owed, then a second clean one and finds no more; and plants one failed and one clean run and finds a third owed. The older roll call tests that state the one-run rule are brought to two, none dropped.
  {id: paper-order-test-runs-clean-twice-a-day; outcome: fl; goal: FL; files: desk/conformance_tape.py, tests/unit/test_conformance_two_runs.py, tests/unit/test_conformance_roll_call.py; evidence: his-2026-12-28; check: tests/unit/test_conformance_two_runs.py::test_a_day_of_one_clean_order_test_is_owed_a_second_and_two_end_it;
      row: RB-1115;
      priority: normal;
      risk: money;
      size: S;
      model: sonnet}
