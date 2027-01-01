- [x] **A strategy's rule sheet also says when its author trades and what results the author printed, and the nightly note counts the sheets that say both** Part of RB-1159, its second small card. It can start now: no file it needs is held.
  Must be true: a rule sheet may hold two more points, the fill time and the author's published figures, each saying whose it is, what is printed and, when it is the author's, the page. A fill time of the author's names the part of the row it is held to, and a row that trades at another time is loose on the fill. The figures are only told, for they are no part of a row; "none printed" is a whole answer. A sheet without the two points is still read as today, and its line says which it lacks. The note's first line counts the judged card rows whose sheet holds both, against all judged. Told, never a vote: no row, freeze, mark or rung is touched.
  Seen failing: 29 Dec 2026, on main a sheet that names a fill time or a printed result is refused as having unknown parts, so neither can be written down for any row.
  Measured on main: 0 of 147 card rows say their author's fill time and printed figures on a sheet at d9c28b5c2.
  Done when: the test named in check: runs the nightly note with a sheet lacking both points and reads 0 whole and both named; with both it reads 1 whole; with another fill time the row is loose on the fill alone; a page left out is refused by name.
  {id: rungs-rule-sheets-say-fill-time-and-printed-results; outcome: ag; goal: enabler; files: lab/rule_sheet.py, tests/unit/test_lab_rule_sheet.py, tests/unit/test_lab_rule_sheet_facts.py; evidence: his-2026-12-29; check: tests/unit/test_lab_rule_sheet_facts.py::test_the_nightly_note_counts_the_sheets_that_say_the_fill_time_and_the_printed_results;
      row: RB-1159;
      priority: normal;
      risk: code;
      size: S;
      model: sonnet}
