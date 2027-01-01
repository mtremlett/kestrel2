- [ ] **URGENT A card that decides from a close is judged at the next open too, and the worse answer is the one kept** Root-blocker row RB-1270, the code audit's third fault. Attack test: a price rule whose whole gain is at its own close.
  Why: many judged cards decide from a close and are filled at that same close. A rule that needs the closing price cannot trade at it exactly, and for one real card that fill was the whole profit.
  Must be true: such a card is asked of every rung twice, its decisions the same: filled at its own close, and at the next open. The worse is told and kept: the lower verdict, and of two alike the lower luck figure. Its row says: judged at its own close and at the next open, the worse kept. An open that cannot be believed makes it wait, as for any card. Two kinds are judged at their own close alone, as today: a rule of the calendar, whose days are known beforehand, and a card on a short list kept beside the frozen rows that gives the author's own words that he trades that close and the digest of the card as read; a card changed since is not on it. No list yet means none is on it, and this card makes none.
  Left alone: every rung and mark, the frozen cards and their rows, and the ticket's own refusal of a card that does not trade at the next open.
  The ladder's mark: MOVES, with the three cards beside this one; one count serves all four.
  Seen failing: 1 January 2027, on main at 4613a32ec, by the board's own command: a made-up card whose gain is gone by the next open is kept as a paper trial.
  Done when: the named test finds that card refused, and the same rule on the list and a calendar rule answered at their own close.
  For the builder: the title starts with feat. It needs lab.judge_counted.mark to cover the board's file and the one that decides a rule again, as the card on the ladder's mark leaves it. The board's file stands at the line limit and may not grow: the second fill and the choice go in the file that decides a rule again. The files that read a card's row are under the frozen cards' mark: use them, change none.
  {id: rungs-close-decided-card-judged-at-the-next-open-too; outcome: ag; goal: AG; files: lab/judge_again.py, lab/judge_board.py, tests/unit/test_lab_judge_again_next_open.py; after: rungs-mark-covers-every-file-an-answer-passes-through; evidence: his-2027-01-01; check: tests/unit/test_lab_judge_again_next_open.py::test_a_card_whose_gain_is_only_at_its_own_close_is_answered_at_the_next_open;
      row: RB-1270;
      priority: urgent;
      risk: money;
      size: M;
      model: sonnet}
