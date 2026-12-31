- [ ] **URGENT Two paper-desk steps that nothing runs are cut to give the desk back room under its line ceiling** Part of RB-1209.
  Deletes: test_the_environment_gives_an_email_door_only_when_its_settings_are_set, test_two_stops_on_one_ticker_rest_apart_by_side
  Must be true: the unused email door rule and the unused list of one side's resting stops are gone with the tests that only held them, the email and stop behaviour the desk does run is unchanged, and no ceiling is raised.
  Seen failing: 30 December 2026, a scan of names found both called by tests only, while the desk has too little room under its line ceiling.
  Done when: the named test finds both steps gone and the email door and the stop sums the desk runs still there.
  Measured on main: 13 lines in the two steps at 17e3e2d2a. The other two names of the row wait: one file is held by an open pull request and one by an open box.
  {id: paper-two-uncalled-steps-are-cut; outcome: fl; goal: enabler; files: desk/messenger_parts.py, desk/paper.py, tests/unit/test_messenger_parts.py, tests/unit/test_paper.py, tests/unit/test_paper_uncalled.py; evidence: his-2026-12-20; check: tests/unit/test_paper_uncalled.py::test_the_two_steps_nothing_runs_are_gone_and_what_the_desk_runs_stays;
      row: RB-1209;
      priority: urgent;
      risk: money;
      size: M;
      model: haiku; waits: 2027-01-14}
