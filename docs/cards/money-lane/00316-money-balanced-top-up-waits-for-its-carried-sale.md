- [ ] **A top-up of the four-line holding refused only because the sale that pays for it was put off is owed too, not lost for a month** Root-blocker row RB-1253. Needed before the re-set of Mon 1 Feb 2027.
  Why: a sale the day's order limit put off is owed the next day. The top-up it pays for is not: with all four lines held the unsent sale has freed no cash, so the top-up is refused as having no room before the limit is asked, and only an order the limit put off is owed. The sale goes next day and its money lies idle until the next month end.
  Must be true: on the month's first session, a line under its aim by more than its band, whose top-up finds no cash for even one share while a sale of the holding's own re-set was put off that day, is owed its top-up as that sale is: on each later session of the same month, the sale first, until some of its shares are done or it is within its band. Its answer on the morning's list says it waits for the sale that pays for it.
  Unchanged: the aim and the price are the month end's. A top-up takes only the cash there, so one asked before its sale has filled is refused again and stays owed. It counts under that day's own limit. A top-up with no cash while no sale was put off is refused as now and owed by nothing. Every first buy, limit, band, size and stop stays as it is, and no line at its aim is traded.
  Beside the card it waits for, which owes a top-up the restart rule could not answer: both kinds are owed by the one list, each line once, and neither drops the other.
  Seen failing: 1 January 2027, on main at ea8407b68, by London's own round: with the limit spent on the first session the sale goes the next day alone, and the top-up never.
  Done when: the named test lives four mornings with one line over its aim, one under by the same pounds and two at theirs: put off never, once and twice. Each time the sale then the top-up go on the first free day, once, the under line ends at its aim, and the four never cost more than they did. A trial on main was green.
  For the builder: the title starts with feat. Tried: the re-set's own loop remembers that a sale of this pass was put off, and gives a top-up with no cash the same kind of answer, which the list of what is owed already reads. Fold an old entry of the lane's notes when adding one.
  {id: money-balanced-top-up-waits-for-its-carried-sale; outcome: fl; goal: FL; files: desk/balanced.py, tests/unit/test_balanced_carried_sale.py; after: money-balanced-buys-nothing-after-a-record-with-no-profit; evidence: records-2027-01-01; check: tests/unit/test_balanced_carried_sale.py::test_a_top_up_whose_month_end_sale_was_carried_is_owed_until_the_sale_has_paid_for_it;
      row: RB-1253;
      priority: normal;
      risk: money;
      size: S;
      model: opus}
