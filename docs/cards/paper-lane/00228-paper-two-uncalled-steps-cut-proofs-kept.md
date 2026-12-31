- [x] **URGENT Two paper-desk steps that nothing runs are cut, and the older proofs that leaned on them now prove what the desk does run** Part of RB-1209. Replaces paper-two-uncalled-steps-are-cut. Re-cuts that set-aside box: it deleted two tests that finished cards still name, so here both tests keep their names and are rewritten.
  Deletes: no test
  Must be true: the unused email door rule and the unused list of one side's resting stops are gone, the email and stop behaviour the desk does run is unchanged, and no ceiling is raised.
  Seen failing: 30 December 2026, a scan of names found both called by tests only, while the desk has too little room under its line ceiling.
  Done when: the named test finds both steps gone and the email door and the stop sums the desk runs still there.
  Measured on main: 12 lines in the two steps at f1eff265b. Both older proofs keep their names.
  {id: paper-two-uncalled-steps-cut-proofs-kept; outcome: fl; goal: enabler; files: desk/messenger_parts.py, desk/paper.py, tests/unit/test_messenger_parts.py, tests/unit/test_paper.py, tests/unit/test_paper_uncalled.py; evidence: his-2026-12-20; check: tests/unit/test_paper_uncalled.py::test_the_two_steps_nothing_runs_are_gone_and_what_the_desk_runs_stays;
      priority: urgent;
      risk: money;
      size: M;
      row: RB-1209;
      model: haiku}
  Keep the names test_the_environment_gives_an_email_door_only_when_its_settings_are_set (now proving the email door itself, refused with no setting and made with all five) and test_two_stops_on_one_ticker_rest_apart_by_side (now proving the account as read keeps each side's stop under its own client).
