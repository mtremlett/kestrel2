- [ ] **URGENT The buy gate lists, beside itself, a few words for every refusal it can make** root-blocker row RB-795. Plan page, piece 1, the paper days: the closed-trade review tells him the truth.
  Why: the review types by hand which limits it did not check, and several are missing. The gate has no list to take them from.
  Must be true: a list BUY_LIMITS stands beside the buy gate: each function the gate asks that refuses, by name (the gate itself and the helpers in its other module among them), with a few plain words for each refusal in it, in order. The words include "lines held", "room", "open risk", "correlation", "liquidity", and words holding "new lines" and "buys a line". A refusal added to the gate without its words turns the named test red.
  Left alone: every limit, what the gate refuses, its words and the order of its checks.
  Seen failing: 1 January 2027, main at 17e13255d: there is no such list.
  Done when: the named test finds one phrase for each refusal the gate can reach.
  {id: money-buy-gate-lists-every-limit-it-asks; outcome: fl; goal: FL; files: desk/orders.py, tests/unit/test_orders_buy_limits.py; evidence: records-2027-01-01; check: tests/unit/test_orders_buy_limits.py::test_orders_buy_limits_name_every_refusal_of_the_buy_gate;
      row: RB-795;
      priority: urgent;
      risk: money;
      size: S;
      model: sonnet}
