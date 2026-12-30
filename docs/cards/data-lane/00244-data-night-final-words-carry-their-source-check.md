- [ ] **The night's source check of the tickets' own lines is said together with their final words, hours before the whole night ends** Part of RB-1215. URGENT: the row is urgent, and the morning's tickets read these lines. A new feature of the night's final words.
  Must be true: when the night says which of the tickets' and the desk rules' lines are final, it also gives the same source check it gives the whole night, for those lines alone, before any other line is asked. No check is changed or dropped, the whole night's check still comes at its end, and no price is asked or written for this.
  Seen failing: on 30 Dec 2026 on main the source check is given only once, after every line of a night that ran over five hours, so lines called final had not yet passed it. This was read from the night's program, not seen in a night's log.
  Done when: the named test runs a night of one tickets' line and one other line, and the log gives the source check of the tickets' line before the broker is asked for the other.
  Called by: lab.universe, in each night's work.
  {id: data-night-final-words-carry-their-source-check; outcome: fl; goal: FL; after: data-night-final-words-have-their-own-home; files: lab/night_final.py, tests/unit/test_lab_night_final_checked.py; evidence: records-2026-12-30; check: tests/unit/test_lab_night_final_checked.py::test_the_tickets_lines_source_check_is_said_before_any_other_line_is_asked;
      row: RB-1215;
      priority: normal;
      risk: code;
      size: S;
      model: sonnet}
