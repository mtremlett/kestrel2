- [ ] **URGENT A buy of the desk's own that does not say how old its price is, is refused by name, and each buyer says it** Root-blocker row RB-789: an order with a missing input is refused by name.
  Why: told no age, the gate asks nothing. An intraday rule's buy never tells it, and a live price whose age was lost is bought on as fresh.
  Must be true: the one send already refuses a desk buy handed on without any of four inputs. The age of its price becomes the fifth, in the same refusal, in the words "how old its price is"; nothing reaches the broker. Each lawful buyer gives it, never an exemption:
  - a daily buy on a live price hands on that price's age; where none came with it, none is made up and it is refused;
  - a daily buy with no live price is sized on its last close and says so by closed_age, made by the card this one waits for, so it goes as today;
  - a whole day lived from saved data buys at the day's open: no age, its bar one day;
  - an intraday rule's buy gives the time since its bar ended, and its rule's bar length.
  Left alone, as by the other four: the zoo's, incubation's and tickets' buys, buy-backs, sales, drills. No limit, size or stop changes, nor the gate.
  Seen failing: 1 January 2027, on main at 219a82f06: a desk buy with no price age was bought in full.
  Older tests to change, no assertion among them: where the shared set of given inputs is used, the order gains an age; the gap-down open hands its live price with one; the intraday rounds' stand-in bars get a real start; the test that refusals are said alike plants bars up to the session before.
  Done when: the named test sees each of these. A trial on main was red in those older tests alone.
  For the builder: leave the one send's file no longer than you found it (the patterns page names it); fold an old entry of the lane's notes when adding one.
  {id: money-book-refuses-a-buy-whose-price-age-is-not-given; outcome: fl; goal: FL; files: desk/book.py, desk/day.py, desk/bar_rounds.py, tests/unit/test_book_price_age.py, tests/unit/test_balanced.py, tests/unit/test_bar_rounds.py, tests/unit/test_book_disagree.py, tests/unit/test_day.py, tests/unit/test_day_send.py, tests/unit/test_day_send_rate.py, tests/unit/test_day_send_untold.py, tests/unit/test_orders.py; after: money-balanced-buys-ask-the-restart-rule-after-a-big-fall; evidence: records-2027-01-01; check: tests/unit/test_book_price_age.py::test_book_refuses_the_desks_buy_whose_price_age_is_not_given_and_every_buyer_gives_it;
      row: RB-789;
      priority: urgent;
      risk: money;
      size: M;
      model: opus}
