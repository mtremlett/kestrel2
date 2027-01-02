- [ ] **URGENT A closed trade's review tells a sale its rule did not order as what it was, and names every limit of the buy gate it did not check** root-blocker row RB-795, with RB-1257's rest. Plan page, piece 1, the paper days: the closed-trade review tells him the truth.
  Why: leaving on time is judged by the day in the sale's order name, never by who ordered it. The limits not checked are typed by hand.
  Must be true:
  - such a sale is told as "go flat" (the desk's part or the test side's), "stand-down" or "its stop". Its line says "exit not judged", never "left late" or "left early", nor a bare "rules kept" ("other rules kept" is fine). Buy, size and costs are still judged;
  - a go flat or stand-down sale has no decision price kept, so its cost is judged against the opening price of the day it filled, where that is held, by the same limit as any other leg. Only where it is not held is the sale's cost told as not checked;
  - in the week, one with nothing else broken is counted neither kept nor broke, but "apart", with how many. A week of only those is still told. One with another break stays broke;
  - what was not checked is the gate's list BUY_LIMITS, each said once, less lines held (judged), with risk a trade kept, read when the message is made.
  Left alone: limits, stops, the cost model, a sale by the rule.
  Seen failing: 1 January 2027, main at 17e13255d, through the evening step: go flat, stand-down and stop sales read "rules kept"; correlation, new lines a day, liquidity and buys a line a day were not named. And, at 7c23c020d, such a sale three pounds under its day's open read "rules kept", its cost not checked.
  For the builder: after both cards named below; title starts with feat. Older tests expecting a go flat sale to be left late now expect no exit cause. His own hand sale is never written to the desk's book: not in this card.
  Done when: the named test sees each of these through the evening step.
  {id: paper-trade-review-names-who-ordered-the-sale-and-each-gate-limit; outcome: fl; goal: FL; files: desk/trade_review.py, tests/unit/test_trade_review_who_ordered.py, tests/unit/test_trade_review.py, tests/unit/test_trade_review_cost.py, tests/unit/test_trade_review_due_day.py, tests/unit/test_trade_review_lines.py, tests/unit/test_trade_review_parts.py, tests/unit/test_trade_review_sale.py, tests/unit/test_trade_review_sides.py, tests/unit/test_trade_review_week.py, tests/unit/test_running_say_review.py; evidence: records-2027-01-01; after: paper-trade-review-judged-at-its-rules-fill-price, money-deep-night-names-the-buy-limits-it-does-not-judge; check: tests/unit/test_trade_review_who_ordered.py::test_trade_review_names_who_ordered_a_sale_and_every_limit_the_buy_gate_asks;
      row: RB-795;
      priority: urgent;
      risk: money;
      size: M;
      model: opus}
