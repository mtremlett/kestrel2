- [ ] **The night does not ask the free archive for days the broker has just given** (Part of RB-1215)
  URGENT: on 30 Dec the night's refresh ran over five hours and held back the hand-off of the tickets. The tickets' own lines now go first and the log names its stages; still left is the archive being asked for every line, even one the broker has answered in full.
  Must be true: a line whose kept prices and the broker's answer together reach the last session with no session missing, on the same price scale, is refreshed with no archive ask and passes every check it passes today; a line the broker refused, left short or gave on another scale (a split) is still asked of the archive; the log also says how long the broker's asks took.
  Seen failing: on 30 Dec the night asked 3,597 lines of the broker and then of the archive as well, for over five hours. Measured on main: 1 archive ask for a line the broker gave in full at 6fdee1954.
  Done when: the test shows a second night asking the archive only for the refused line and the split line, none for the line the broker gave in full, whose new day is kept as the broker's, and the log saying the broker's seconds.
  {id: data-night-no-archive-ask-for-brokers-days; outcome: fl; goal: FL; files: lab/universe.py, lab/universe_broker.py, tests/unit/test_lab_universe_no_second_ask.py; evidence: records-2026-12-30; check: tests/unit/test_lab_universe_no_second_ask.py::test_a_line_the_broker_gave_in_full_is_not_asked_of_the_archive;
      row: RB-1215;
      priority: normal;
      risk: code;
      size: M;
      model: sonnet}
