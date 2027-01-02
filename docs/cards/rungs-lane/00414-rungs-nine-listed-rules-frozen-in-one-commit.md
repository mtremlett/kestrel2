- [ ] **The nine rules of the strategy list of 21 December are frozen in one commit, and a changed rule is named**
  Root-blocker row RB-1331. Called by: lab.search_door.
  Why: all nine (permanent trend, winter, mix control, risk trend, dual bonds, trend speeds, canary, bonds agree, chosen mix) have been on main since 22 December and every backtest refuses them, because the file of their marks was never written: step P4 of the list's own plan had no card. Each is fast enough and written; nothing else refuses them.
  Must be true: the file the door reads holds one mark for each of the nine, as the door itself works it out, and the digest of the list they were written from, strategy-list-frozen-2026-12-21 in the notes, which the seat gives the builder. Before the commit a second reader sets each rule's numbers beside that list and the pull request says what was found; a rule that differs is not frozen and is named. A rule's file is not changed here. No result is looked at before the freeze, and the one run of the nine is not started: it waits for the ladder's hold to be lifted.
  Seen failing: 2 January 2027, on main at 0aef068b3: the door answers for each of the nine that it is not frozen in search_registered.toml, and no such file exists.
  Done when: the named test finds all nine let through by the door, and one changed line in a copy of a rule refused with that rule named.
  {id: rungs-nine-listed-rules-frozen-in-one-commit; outcome: ag; goal: AG; files: lab/search_registered.toml, manifest/rungs.toml, tests/unit/test_lab_search_registered.py; evidence: job-library-backtest; check: tests/unit/test_lab_search_registered.py::test_the_nine_rules_pass_the_door_and_a_changed_one_is_named;
      row: RB-1331;
      priority: high;
      risk: code;
      size: S;
      model: sonnet}
