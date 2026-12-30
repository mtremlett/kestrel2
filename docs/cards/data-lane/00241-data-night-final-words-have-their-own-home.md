- [ ] **The night's final words for the tickets look at every line the tickets and the desk's rules read, the desk's own London lines among them** Part of RB-1215. URGENT: the row is urgent, and today the night can say the tickets' lines are final while saying nothing about twenty of them, lines the desk trades among them. Replaces data-night-final-words-cover-the-desks-own-lines.
  Must be true: when the night says which of the tickets' lines are final, every line the tickets and the desk's rules read has been looked at, and each one without its last trading day is named as not final, whether or not the night asks for it. No new price is asked for and no check changes. The judging of what is final has a home of its own, and the night's broker pass ends shorter than it was.
  Seen failing: on 30 Dec 2026 on main the night's final words counted only the lines on its own list, which leaves out twenty that the tickets and the desk's rules read. The first card for this ended blocked that day, because mending it inside the broker pass needs a written record that a lane may not write.
  Done when: the named test runs a night that does not list two of the desk's London lines, one held and one not, and the final words name the one not held and not the other.
  This is a new home for the judgement, not one more mend of the broker pass: title the change as a feature. It adds a new module and takes the judgement out of the old one.
  Called by: lab.universe, in each night's work.
  {id: data-night-final-words-have-their-own-home; outcome: fl; goal: FL; files: lab/night_final.py, lab/universe_broker.py, manifest/data.toml, tests/unit/test_lab_night_final.py; evidence: records-2026-12-30; check: tests/unit/test_lab_night_final.py::test_the_final_words_name_a_desk_line_the_night_does_not_list_and_does_not_hold;
      priority: normal;
      risk: code;
      size: S;
      model: sonnet;
      row: RB-1215}
