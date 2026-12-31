- [ ] **URGENT A tickets' copy with dividends that comes a session short is asked again before the night ends, and is named not final until it is whole**
  Root-blocker row RB-1215. The night now starts at 01:05 and asks the tickets' copies first, about a minute in, and never again.
  Must be true: a copy with dividends of a tickets' line whose newest day is not its last session is named not final, and is asked once more after all the other copies, so it holds the last session by the night's end when the free source has it by then. One still short is named in the night's last words. No whole copy is asked twice, no price is made up, and no check of a price is loosened.
  Seen failing: on main at af090880f the named test finds such a copy still ending a session short when the night is over; and in the store on 31 December 2026 at 20:57, all 17 United States copies the tickets read, the board's ten funds among them, end on 29 December, while 1,126 others hold 30 December; the night's log called 24 lines final and named none of the 17 but NVDA and MSTR, for another reason.
  Done when: the named test gives the copy a session short at the first ask and whole at the next, and finds it whole when the night ends.
  Held card 00245 and the draft change #8152 name the same file; 00245's work is already on main, its tick waiting in #9357. Only the turns in which the copies are asked change here, and nothing other modules use.
  {id: data-night-asks-again-for-a-short-dividend-price; outcome: fl; goal: FL; files: lab/universe.py, tests/unit/test_lab_universe_short_copies.py; evidence: records-2026-12-30; check: tests/unit/test_lab_universe_short_copies.py::test_a_tickets_copy_a_session_short_is_whole_by_the_nights_end;
      row: RB-1215;
      priority: urgent;
      risk: code;
      size: M;
      model: opus}
