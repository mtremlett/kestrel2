- [ ] **The four-line holding's first day is lived on the pretend broker before the paper account sees it**
  Part of NORTH_STAR G3, step 1b of the plan of 31 December. The holding has never been lived from its switch to the next morning's check. A rehearsal alone: no rule, limit or size changes; a fault it finds is mended only in its own card.
  Must be true: with the switch file in place, London's first round of the day places the four buys, each at the shares the holding's own sizing aims at. One line filled in part is booked at the shares that came, its stop rests for those shares, and a second pass that day buys no more of it. Every line bought has its stop resting at the broker for the shares held. The next morning's check finds no line, share or stop on which the book is not the broker's. With one share of another fund on the same index held (the S&P 500 fund the book holds today), the holding's own S&P 500 line is refused, never bought beside it: the refusal is on the morning's list by name, naming the fund held and the 0.90 limit, and the other three are bought. Once that share is sold, the next morning's first round buys the missing line and none of the other three again. That follows his 29 December ruling: the 0.90 limit stays, and the fund in the way is sold first.
  Seen failing: on 31 December 2026 no test lived the switch, the round, a part fill and the next morning together. A probe of the four buys with that one share held saw the S&P 500 line refused as moving 1.00 with it, over the 0.90 limit, and the other three bought.
  Done when: the named test lives the day and the next morning on made-up prices twice, once with nothing else held and once with the one share held and then sold, and finds each of these.
  {id: money-four-line-first-day-is-rehearsed; outcome: fl; goal: FL; files: tests/unit/test_balanced_first_day.py; evidence: his-2026-12-31; check: tests/unit/test_balanced_first_day.py::test_the_four_lines_first_day_and_next_morning_hold_with_a_part_fill_and_a_same_index_share;
      row: none;
      priority: urgent;
      risk: money;
      size: M;
      model: opus}
