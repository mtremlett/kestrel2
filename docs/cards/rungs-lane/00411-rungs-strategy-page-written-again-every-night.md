- [ ] **The page of every strategy is written again each night, even on a night no ticket is handed over**
  Part of RB-1276. The plan page's checked gaps of 1 January, goal O2, its third step. It waits for the card that counts the different bets, which changes the same hand-off. Why: the page is made only when somebody runs its command, so what it says of paper, weather and tickets goes stale without a word.
  Must be true: the nightly hand-off writes the page after its own work is done, so the page shows the tickets of that night. On a night the hand-off refuses, the page is written all the same. A page that cannot be written is named in the night's note with its cause and the day the page still there was made, or that there is none; the hand-off's tickets and its own ending stand as they were. Left alone: what the page says, every ticket, order, size and mark. The attack run covers the hand-off's file, so the command that tries the attacks is run once after this lands.
  Seen failing: 2 January 2027, on main at c166d3690: the hand-off ends, on a night with tickets refused, and no page is there.
  Done when: the named test runs the hand-off on a night that hands over and on one that refuses, and finds the page made on both. With the page made to fail, the note names the cause and the night ends as it would have.
  {id: rungs-strategy-page-written-again-every-night; outcome: ag; goal: enabler; after: rungs-different-bets-in-the-paper-book-counted; files: lab/judge_handoff.py, tests/unit/test_lab_strategy_page_nightly.py; evidence: his-2027-01-01; check: tests/unit/test_lab_strategy_page_nightly.py::test_the_page_is_written_each_night_even_when_no_ticket_is_handed_over;
      row: RB-1276;
      priority: normal;
      risk: code;
      size: S;
      model: sonnet}
