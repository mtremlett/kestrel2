- [ ] **URGENT The store fill asks for every newest bar before it asks for any older history** Part of RB-700. The morning check of the price store has found thousands of its cells short every day since 24 December.
  Must be true: in one batch of the store fill, every ask for a line's newest bars goes out before any ask for older history, whichever group of lines it is in. Among the newest asks, and again among the older ones, the order is the one used today. Nothing else changes: the same asks are owed, a batch holds as many pages as today, and the morning check counts and fails as today. The change adds no line to desk. Called by: desk.store_fill.fill, which the runner's greenkeeper job runs.
  Seen failing: on main at 684b45a83 the named test fails: the third ask out is older history while newest bars are still owed. Read on the store on 31 December, writing nothing: 12,699 asks were owed, 6,681 of them older history; a night batch holds about 1,190 pages, and the middle one of the 5,593 newest asks stood at place 3,970 in the queue, the last at place 12,626. The morning check that day found 7,868 of 33,997 held cells short.
  Done when: the named test runs a batch on a made-up store where one line is owed older history and others their newest bars, and no older ask goes out before the last newest one.
  {id: data-store-fill-newest-bars-before-older-history; outcome: ag; goal: AG; files: desk/store_fill.py, tests/unit/test_store_fill_newest_first.py; evidence: records-2026-12-31; check: tests/unit/test_store_fill_newest_first.py::test_every_newest_bar_ask_goes_out_before_any_older_history_ask;
      row: RB-700;
      priority: urgent;
      risk: code;
      size: S;
      model: sonnet}
