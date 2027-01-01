- [ ] **URGENT A catalogue rule changed since it was judged has no ticket and is asked again** Root-blocker row RB-1270, the code audit's second fault, the part left out of the card on the ladder's mark. Attack test: an edit to a file that decides a rule.
  Why: a faithful card's answer is kept with the mark of its row and code, and a card changed since has no ticket. A rule of the catalogue has no such mark: its row, its own file or a part it is made of can be edited and the answer given to the rule before still trades.
  Must be true: each kept answer of a catalogue rule carries a mark of the rule as it was judged: its row as the book gives it, the file it is written in, and the files of the parts its row names. While that mark is not the one it has now, its ticket is refused before any price is read, with its name and that it changed since the board judged it, and the hand-off asks it again as it does a card. An answer kept without the mark is asked again once. A change to a part moves the rules that name that part and no other; the board's first four, whose file is under the ladder's own mark, and every card stay as they are.
  Left alone: every rung, mark and band, and the kept rows.
  The ladder's mark: does not move.
  Seen failing: 1 January 2027, on main at 57051219f: after an edit to the part that decides it, a paper trial keeps its ticket and is not asked again.
  Done when: the named test keeps three paper trials, edits a part, a rule's own file, a part none of them uses and a catalogue row, and each time finds the rule it decides, and that one alone, without a ticket and asked again.
  For the builder: the title starts with feat. Call the module judge_rule_mark. The freeze of the cards names a row's parts already. Its line in the lane's own manifest rides with it. Two open pull requests, #8371 and #8517, also change the ticket's file.
  {id: rungs-answer-stands-only-for-the-rule-as-it-was-judged; outcome: ag; goal: AG; files: lab/judge_rule_mark.py, lab/judge_ticket.py, lab/judge_results.py, tests/unit/test_lab_judge_rule_mark.py; after: rungs-yearly-gain-is-the-compounded-one; evidence: his-2027-01-01; check: tests/unit/test_lab_judge_rule_mark.py::test_a_rule_changed_since_it_was_judged_has_no_ticket_and_is_asked_again;
      row: RB-1270;
      priority: urgent;
      risk: money;
      size: M;
      model: sonnet}
