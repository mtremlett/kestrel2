- [ ] **The night names each line the tickets and the desk's rules read whose last trading day is not held, its own traded London lines among them** Part of RB-1215. URGENT: the row is urgent, and today the night can say the tickets' lines are final while saying nothing about twenty of them, lines the desk trades among them, because they are not on the night's own list.
  Must be true: when the night says the tickets' lines are final, every line the tickets and the desk's rules read has been looked at, and each one without its last trading day is named as not final, whether or not the night asks for it. No new price is asked for and no check changes.
  Seen failing: on 30 Dec 2026 on main the night's final words counted only the lines on its own list, which leaves out twenty that the tickets and the desk's rules read.
  Done when: the named test runs a night that does not list two of the desk's London lines, one held and one not, and the final words name the one not held and not the other.
  {id: data-night-final-words-cover-the-desks-own-lines; outcome: fl; goal: FL; after: data-night-tickets-copies-with-dividends-first; files: lab/universe_broker.py, tests/unit/test_lab_universe_tickets_desk_lines.py; evidence: records-2026-12-30; check: tests/unit/test_lab_universe_tickets_desk_lines.py::test_the_final_words_name_a_desk_line_the_night_does_not_list_and_does_not_hold;
      row: RB-1215;
      priority: normal;
      risk: code;
      size: S;
      model: sonnet}
