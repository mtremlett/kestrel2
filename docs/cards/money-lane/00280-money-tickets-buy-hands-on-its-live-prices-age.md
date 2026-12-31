- [x] **A judged strategy's ticket is not bought on a live price more than two bars old**
  Root-blocker row RB-888: a buy on a stale price is refused by name, a sale never. Part of step 5 of the plan of 31 December: the limits that never run. The round now hands the age of each live price to the gate with the desk's own buys (#9280). It does not hand it on with the judged strategies' tickets, which are sized on that same live price. A ticket is what the paper desk last bought, on 29 December.
  Must be true: the ages the round already reads reach the tickets' round, and each ticket's buy carries its line's age to the one gate, as the desk's own buy does. One whose live price is older than the gate's own two bars is not sent, and the morning's list says so by name with the age. One within two bars goes as today. A line with no bar yet today goes as today, on its last close: its age is not told and nothing is guessed. A ticket's sale is never stopped by it. The zoo's and the incubating rules' buys are handed no live price, so they are left as they are. No limit, size or stop changes, and the gate is not touched.
  Seen failing: on main at 684b45a83 London's round with one judged strategy's ticket, on a line whose newest five-minute bar had ended 25 minutes before, sent the buy.
  Done when: the named test lives London's round on made-up prices three times: a ticket on a price exactly two bars old and one on no price at all are bought, one share each, and the one on the older price is refused by name with nothing sent.
  {id: money-tickets-buy-hands-on-its-live-prices-age; outcome: fl; goal: FL; files: desk/day.py, desk/tickets.py, tests/unit/test_rounds_ticket_stale_price.py; evidence: his-2026-12-31; check: tests/unit/test_rounds_ticket_stale_price.py::test_a_tickets_buy_on_a_live_price_over_two_bars_old_is_refused_by_name_and_a_fresh_one_goes;
      row: RB-888;
      priority: urgent;
      risk: money;
      size: S;
      model: opus}
  The builder's note: the round already hands the ages to the day; pass them on through the rounds that stand apart to the tickets' round, as a last argument that may be left out, so no older test changes, and set the line's own on the order in the ticket's buy. A trial of this, two files and about 20 lines, was green on the named test, ten neighbouring test files and the fast check.
