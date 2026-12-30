- [ ] **The night's broker asking says how many lines are done of how many as it goes, so slow is told from stuck** Part of RB-1215. URGENT, because on 30 Dec 2026 nobody could tell for an hour whether the night was slow or stuck, while the tickets waited on it.
  Must be true: while the night asks the broker for daily prices, its log names that stage and says how many lines are done of how many after every conversation with the broker.
  Seen failing: on 30 Dec 2026 the night ran over five hours and its log named no stage and no count.
  Done when: the test asks the broker for three conversations' worth of lines and sees the count of the first said before the second conversation begins.
  Measured on main: no line at all in over five hours, 30 Dec, at 912394fa8.
  {id: data-night-broker-pass-says-how-far-it-has-got; outcome: fl; goal: FL; files: lab/universe_broker.py, tests/unit/test_lab_universe_broker_progress.py; evidence: records-2026-12-30; check: tests/unit/test_lab_universe_broker_progress.py::test_the_broker_pass_says_how_many_lines_are_done_of_how_many_as_it_goes;
      row: RB-1215;
      priority: normal;
      risk: code;
      size: S;
      model: sonnet}
