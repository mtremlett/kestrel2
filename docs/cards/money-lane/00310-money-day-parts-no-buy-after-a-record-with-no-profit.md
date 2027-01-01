- [ ] **URGENT No buy goes after a session whose record has no profit for the desk, until a later record has one** Root-blocker row RB-1014, the second way a fall is missed. It goes before the four-line holding's switch is placed.
  Why: a record whose book is not the broker's keeps its profit blank, and the restart rule reads a blank as nothing lost. A book that fell past the limit on such a day is bought for the next morning.
  Must be true: while the last record has neither a profit nor the desk's own side of it, the restart rule refuses each buy by its name, naming that day and saying it has no profit. Every buyer asks that rule already. A blank day with a later record that has a profit is settled: that profit runs from the last record that had one, so the blank day's loss is in it. A record blank for the machinery test's side alone, with the desk's own side known, holds nothing. His release does not lift it; a record with a profit does. Sales, stops and go-flat are never held.
  What it costs, said plainly: one line that differs at the evening's record stops the whole desk's buying the next day, not that line's alone. Of the desk's first thirty-three records twelve were blank so, in November and December.
  Unchanged: what makes a record blank, the message that the day's loss cannot be judged, every limit and wait.
  Seen failing: 1 January 2027, on main at 9245a549b: the holding bought all four lines the session after a blank record.
  Done when: the named test sees all four refused after a blank last record, a month-end sale still go, and the four bought when the blank was made good or the desk's side is known. A trial on main was green.
  For the builder: the title starts with feat. It is one more reason beside the owed one in the same small function. Three older tests say the other line is still bought after such a day, or that a later gate is the one that answers: make them say the buy is refused naming the day, and that the sale and the message still go. The lane's notes are full: fold an old entry when adding one.
  {id: money-day-parts-no-buy-after-a-record-with-no-profit; outcome: fl; goal: FL; files: desk/day_parts.py, tests/unit/test_day_parts_blank_record.py, tests/unit/test_rehearse_december_fifteen.py, tests/unit/test_rehearse_december_ledger.py, tests/unit/test_tickets.py; after: money-day-parts-no-buy-while-a-past-record-is-owed; evidence: records-2027-01-01; check: tests/unit/test_day_parts_blank_record.py::test_day_parts_lets_no_buy_go_after_a_record_with_no_profit_for_the_desk;
      row: RB-1014;
      priority: urgent;
      risk: money;
      size: S;
      model: opus}
