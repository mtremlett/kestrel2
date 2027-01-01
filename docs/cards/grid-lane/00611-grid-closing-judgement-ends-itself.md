- [ ] **URGENT The search's closing judgement ends itself after a short stretch and carries on at the next call** Part of RB-829. URGENT: the search job has failed again and again because it is still running when the ladder needs the machine, and is ended by hand. This mends the set-aside job-grind-red3-2084434661.
  Must be true: after a short stretch the closing judgement opens no further kept file, ends well and says how many are left. Files never judged, or changed since, are judged first, so every call moves on. A call reads each line's prices once, however many kept files the line has.
  Seen failing: 31 Dec 2026, the job ended by hand three runs running for the ladder, after 2,050,401 tries counted. Measured on main: 83,535 kept files over 7,371 lines and time frames, one read of a line's daily prices 0.36 seconds, and the judgement reads them again for every file, with no time limit, at f1eff265b.
  Done when: the named test gives the command three kept files over two lines and no time to spare, sees one more judged at each call with the number left said, and then sees each line's prices read once.
  goal: AG
  {id: grid-closing-judgement-ends-itself; outcome: ag; goal: AG; after: grid-waiting-find-carries-every-try; files: lab/grid_queue.py, tests/unit/test_lab_grid_queue_stretch.py; evidence: job-grind; check: tests/unit/test_lab_grid_queue_stretch.py::test_the_closing_judgement_ends_after_its_stretch_and_the_next_call_carries_on;
      row: RB-829;
      priority: urgent;
      risk: code;
      size: S;
      model: haiku}
