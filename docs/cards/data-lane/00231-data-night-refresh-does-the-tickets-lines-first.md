- [ ] **The night's price refresh does the tickets' own lines first and says they are final, before it starts the thousands of other lines** Part of RB-1215. URGENT, because the tickets cannot be handed off until the refresh ends, and on 30 Dec 2026 that left no fresh tickets for hours.
  Must be true: the lines the tickets and the desk's own rules read (the scored funds, their London twins and the desk's own lines) are asked of the broker and the archive first, with every check they pass today, and the night says they are final before any other line is asked. The rest follows as before.
  Seen failing: on 30 Dec 2026 the night asked 3,597 lines for over five hours, in no order that put the tickets' lines first, and nothing was final until the end.
  Done when: the test runs a night with an ordinary share listed ahead of a scored fund and sees the fund asked first, and the words "tickets' lines final" said before the share is asked.
  Measured on main: over 326 minutes with no tickets' lines final, 30 Dec, at 912394fa8.
  {id: data-night-refresh-does-the-tickets-lines-first; outcome: fl; goal: FL; files: lab/universe.py, lab/universe_parts.py, tests/unit/test_lab_universe_tickets_first.py; evidence: records-2026-12-30; check: tests/unit/test_lab_universe_tickets_first.py::test_the_night_asks_the_tickets_lines_first_and_says_they_are_final;
      row: RB-1215;
      priority: normal;
      risk: code;
      size: M;
      model: sonnet}
