- [ ] **URGENT The desk sheds the tally of missed signals by rule that nothing on the desk asks for** Part of RB-1208, its first and smallest cut: the desk stands a few lines under its ceiling, so the next urgent desk card that adds a line goes red. The tally was written on 19 December to count last week's refused signals by the rule that refused them. No job, message or module ever came to ask for it; only its own test does. He is told last week's blocked signals by another part of the desk, which stays.
  Must be true: the tally and what only it needed are gone, about twenty lines, with no line squeezed and nothing moved elsewhere to dodge the count; the ceiling stays where it is. The list of missed signals, each with its line's later move, reads as before, and so does last week's list of blocked signals that reaches him. No order, stop, limit, alarm, message or saved record changes. The other tests of the missed signals are green unchanged.
  Seen failing: 30 Dec 2026, a search of every module of the desk and the lab on main found no caller for the tally, while the desk had six lines of room left.
  Done when: the test reads every module of the desk and the lab and finds each part offered by the missed signals' module asked for by one of them, none by a test alone.
  Deletes: test_the_weeks_refused_signals_are_counted_by_rule_with_how_each_rules_lines_then_did
  Measured on main: 90 lines at e9e45465f.
  {id: money-missed-signals-tally-nobody-asks-for-goes; outcome: fl; goal: enabler; files: desk/missed.py, tests/unit/test_missed.py; evidence: his-2026-12-10; check: tests/unit/test_missed.py::test_every_part_of_the_missed_signals_is_asked_for_by_the_desk_or_the_lab;
      row: RB-1208;
      priority: urgent;
      risk: money;
      size: S;
      model: haiku}
