- [ ] **URGENT The four-line holding buys nothing after a session whose record has no profit, and no buy of its is lost by it** Root-blocker row RB-1014. It goes before the holding's switch is placed.
  Why: a record keeps its profit blank when the book is not the broker's, and the restart rule reads a blank as nothing lost. So the holding, which takes most of the pot, buys the morning after a day whose loss nobody knows.
  Must be true: while the last record has neither a profit nor the desk's own side of it, each of the holding's buys, the first buy of a line and the month-end top-up, is refused by its order's name, naming that day and saying it has no profit. A blank day with a later good record is settled: its loss is in the later one. A record blank for the machinery test's side alone holds nothing. A sale is never held.
  The holding alone: the five, the judged tickets and every other buyer buy as today, by seat #1164's decision of 1 January, and the two December tests that say the other line is still bought stay as they are. The shared restart rule is not changed.
  No buy is lost: a first buy refused is asked again each morning, as now. A month-end top-up refused because the restart rule could not be answered (this blank, a record not made yet, an unread index) stays owed on each later session of the month until its shares are done or it is in its band, beside the one the order limit put off: same aim, same price, sales first, once.
  Unchanged: a top-up refused while a known fall's wait runs, every limit, size and stop.
  Seen failing: 1 January 2027, on main at ef222ccc4: after a blank record the holding bought its three lines.
  Done when: the named test lives three mornings, blank once, twice, made good and not made yet, with lines held and with none. A trial was green.
  For the builder: the title starts with feat. Tell an owed top-up by the words its refusal is kept with on the first session's list, which is absent when nothing was refused. Fold an old entry of the lane's full notes when adding one.
  {id: money-balanced-buys-nothing-after-a-record-with-no-profit; outcome: fl; goal: FL; files: desk/balanced.py, tests/unit/test_balanced_blank_record.py; after: money-day-parts-no-buy-while-a-past-record-is-owed; evidence: records-2027-01-01; check: tests/unit/test_balanced_blank_record.py::test_balanced_buys_wait_for_a_record_with_a_profit_and_none_is_lost;
      row: RB-1014;
      priority: urgent;
      risk: money;
      size: S;
      model: opus}
