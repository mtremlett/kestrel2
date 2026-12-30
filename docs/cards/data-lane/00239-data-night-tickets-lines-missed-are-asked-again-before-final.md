- [ ] **A line of the tickets or the desk's rules that the broker did not reach is asked once more before the night says which of those lines are final** Part of RB-1215. URGENT: the row is urgent, and these lines feed the tickets and the desk's own rules.
  Must be true: when the broker was not reached or not heard for a line the tickets or the desk's rules read, it is asked once more straight away, and its answer is kept, before the night says those lines are final and before any other line is asked. It is asked only within the night's asking time, and no check changes.
  Seen failing: on 30 Dec 2026 on main such a line is asked again only at the end of the whole night's work, which that day ran over five hours, so until then it stands on the free source or is not final. This was read from the night's program, not seen in a night's log.
  Done when: the named test runs a night in which the broker misses a desk line on its first ask, and the line is asked again and kept as the broker's before any other line is asked.
  {id: data-night-tickets-lines-missed-are-asked-again-before-final; outcome: fl; goal: FL; after: data-night-final-words-cover-the-desks-own-lines; files: lab/universe.py, lab/universe_broker.py, tests/unit/test_lab_universe_tickets_asked_again.py; evidence: records-2026-12-30; check: tests/unit/test_lab_universe_tickets_asked_again.py::test_a_tickets_line_the_broker_missed_is_asked_again_before_any_other_line;
      row: RB-1215;
      priority: normal;
      risk: code;
      size: M;
      model: sonnet}
