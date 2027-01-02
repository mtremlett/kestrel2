- [ ] **The Monday line names the refused signals that fell as well as those that rose, and counts any with no later price** NORTH_STAR M5, his order O869: each refusal is followed afterwards, so that he sees whether it saved or cost money. Today only the winners are named.
  Must be true: beside the missed winners, the five largest falls among last week's refused signals are named in the same form, largest first, the rest counted; and the signals whose line has no later price are counted and named, never left out in silence. Nothing is loosened and no buy is refused by it.
  Seen failing: 2 January 2027, on main at 0aef068b3, by test: the signals that fell are in the average alone and the one with no price is not named.
  Done when: the named test finds one winner, two that fell in order of size and one with no later price, each named once.
  For the builder: the title starts with feat. The winners' words and order stay as they are.
  {id: money-monday-line-names-refused-signals-that-fell; outcome: fl; goal: FL; files: desk/day_told.py, desk/missed.py, tests/unit/test_day_told_refused_losers.py; after: money-no-bank-rate-kept-is-told-once; evidence: his-2026-12-28; check: tests/unit/test_day_told_refused_losers.py::test_the_monday_line_names_the_refused_signals_that_fell_and_counts_those_unpriced;
      row: none;
      priority: normal;
      risk: code;
      size: S;
      model: sonnet}
