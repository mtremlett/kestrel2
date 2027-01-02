- [x] **The evening message names the longest time the desk went without a round while the markets were open** Part of RB-572. It is one of the things the evening card must say, and none on main says it.
  Must be true: each evening his message says the longest stretch between two rounds of the day, in minutes, with when it began and ended on a UK clock. The stretch is counted from the London open to the New York close, so a late first round or an early last one shows too. No order, figure or verdict moves.
  Seen failing: 29 Dec 2026, on main a day with two hours and no round at all sends an evening message that says nothing of it.
  Measured on main: 0 lines of the evening message name a gap between rounds, at 3c48be670.
  Done when: the test runs the desk's rounds through a day with one two-hour hole and finds the evening message naming 120 minutes and when the hole began and ended.
  {id: paper-evening-names-the-longest-gap-between-rounds; outcome: fl; goal: FL; files: desk/running.py, desk/messenger.py, tests/unit/test_messenger.py, tests/unit/test_running_round_gap.py; evidence: his-2026-12-22; check: tests/unit/test_running_round_gap.py::test_the_evening_names_the_longest_gap_between_the_days_rounds;
      row: RB-572;
      priority: urgent;
      risk: code;
      size: M;
      model: sonnet}
