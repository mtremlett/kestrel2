- [x] **A buy sized on a live price more than two bars old is refused by name in the desk's own round**
  Root-blocker row RB-789: an order with a missing input is refused by name. Part of step 5 of the plan of 31 December: the limits that never run. The gate already refuses a buy on a stale price when it is told the price's age. Nothing tells it: the round reads each line's newest five-minute bar and hands on the price without its age.
  Must be true: the round hands on how old each live price was when it read it, counted from the end of its bar, and that age reaches the one gate with the buy. A desk buy whose live price is older than the gate's own two bars is not sent, and the morning's list says so by name with the age. One within two bars goes as today. A line with no bar yet today goes as today, on its last close: its age is not told and nothing is guessed. A sale is never stopped by it. No limit, size or stop changes, and the four-line holding, which is handed no live price, buys as today.
  Seen failing: on main at 6b9e8de91 a round with one rule buying a line whose newest bar had ended 25 minutes before sent the buy. No program of the desk hands the gate a price's age; its own test alone does.
  Done when: the named test lives London's round on made-up prices three times: a price exactly two bars old and no price at all are bought, and the older one is refused by name with nothing sent.
  {id: money-round-refuses-a-buy-on-a-stale-live-price; outcome: fl; goal: FL; files: desk/rounds.py, desk/day.py, desk/book.py, desk/orders.py, tests/unit/test_rounds_stale_price.py; evidence: his-2026-12-31; check: tests/unit/test_rounds_stale_price.py::test_a_buy_whose_live_price_is_over_two_bars_old_is_refused_by_name_and_a_fresh_one_goes;
      row: RB-789;
      priority: urgent;
      risk: money;
      size: M;
      model: opus}
