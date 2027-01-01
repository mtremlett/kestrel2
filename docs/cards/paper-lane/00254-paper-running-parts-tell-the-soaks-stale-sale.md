- [ ] **URGENT The machinery test's sale before the close is told too when it goes on a stale price** Root-blocker row RB-888: a sale is never stopped by a stale price, it is told. The last seller left out of the telling.
  Why: every sale of a round on a stale price is put on the record by name with the price's age. The share an intraday machinery test still holds is sold near the close, or at the next open, by its own step after the rounds, outside that telling. That sale exists because the line's last bar never came, so its price is the likeliest of all to be stale.
  Must be true: when that sale has gone on a live price more than two of its bars old, the record says so once a day under the test's own name, with the line, the age and the bar, in the same words and by the same rule as every other sale's, never a second copy. Like the rest of the machinery test's words it goes on the record, not to the phone. It is worked out after the last of these sales has been sent: it never holds, delays, resizes or refuses one, and its own fault stops nothing. A fresh price adds nothing.
  Not covered, and why: go flat. It acts on the operator's flag alone, reads no price, sells at the market and names each sale already; reading the price store there would put one more thing that can fail in the path that must not.
  Left alone: which shares are sold and when, every limit, size and stop.
  Seen failing: 1 January 2027, on main at ea8407b68, by the desk's own step: a little before the close the share was sold on a price more than two bars old and nothing said so.
  Done when: the named test, by the desk's own step, sees the share sold each time: told once over two steps on an old price, not told on a fresh one, and sold all the same when the telling fails. A trial on main was green.
  For the builder: the title starts with feat. Tried: the step's sales run inside the telling the rounds already use. Fold an old entry of the lane's notes when adding one.
  {id: paper-running-parts-tell-the-soaks-stale-sale; outcome: fl; goal: FL; files: desk/running_parts.py, tests/unit/test_running_parts_stale_sale.py; evidence: records-2027-01-01; check: tests/unit/test_running_parts_stale_sale.py::test_the_soaks_sale_before_the_close_on_a_stale_price_is_told_once_with_its_age;
      row: RB-888;
      priority: urgent;
      risk: money;
      size: S;
      model: opus}
