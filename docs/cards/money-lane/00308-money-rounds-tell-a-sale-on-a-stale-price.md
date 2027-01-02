- [x] **URGENT A sale that goes on a stale price is told to the operator by name with the price's age, whichever seller sent it** Root-blocker row RB-888: a buy on a stale price is refused by name; an exit is never stopped by it, it is told. This is the telling half.
  Why: the gate has words for a sale on a stale price, but the one send hands it an age only for a buy and drops the words it gives back. The sale goes and nobody is told.
  Must be true: when a sale has gone on a live price more than two of its bars old, the operator gets one message a day for that order: its id, the line, the age and the bar, in the gate's own words by its own rule, never a second copy. It is worked out after the send: it never holds, delays, resizes or refuses a sale, and its own fault stops no other order. A sale that went before the round failed is still told. A fresh price adds nothing.
  Covered: in the daily round the strategies, strangers, yields, incubation, tickets, the holding's month-end sale and the stop pass's thirds; in the intraday rounds each rule's sale and both stop passes' thirds. The zoo's go on the record under its name, not to the phone, as today.
  Not covered, and why: go-flat (the black swan's sale too) reads no price, sells all at the market and names each sale already. The loss limits stop buys and send no sale. A resting stop is the broker's to fire. The soak's sale before the close is a one-share machinery test. A line with no live bar today has no age to tell.
  Left alone: every buy, the gate, every limit, size and stop.
  Seen failing: 1 January 2027, on main at 00e0f749e: London's round sold nine shares on a price five bars old and said nothing of the price.
  Done when: the named test sees a strategy's, a ticket's, a third's and an intraday rule's sale each go and be told, and one on a fresh price go with no age said. A trial on main was green.
  For the builder: the title starts with feat. Tried: the send's answer carries its sale (not compared), the day's one send fills it, and one function beside the intraday rounds reads the answers and live prices. An older test finds the live-price reader by name in the daily round's module: keep it there. Leave the one send's file no longer than found (the patterns page names it). Fold an old entry of the lane's notes when adding one.
  {id: money-rounds-tell-a-sale-on-a-stale-price; outcome: fl; goal: FL; files: desk/book.py, desk/day_send.py, desk/rounds.py, desk/bar_rounds.py, tests/unit/test_rounds_stale_sale.py; after: money-book-refuses-a-buy-whose-price-age-is-not-given; evidence: records-2027-01-01; check: tests/unit/test_rounds_stale_sale.py::test_rounds_tell_a_sale_that_went_on_a_stale_price_with_its_age_whoever_sells;
      row: RB-888;
      priority: urgent;
      risk: money;
      size: M;
      model: opus}
