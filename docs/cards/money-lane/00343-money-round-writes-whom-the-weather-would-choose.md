- [ ] **Each round writes down which strategies the weather would have chosen, and moves no order by it** NORTH_STAR S6, RB-1118: seen on paper first, so that a later ruling to let the weather choose rests on a record.
  Must be true: after a round's orders, one note on the desk's record says the market's weather at the round, the strategies written down as best for it, and which strategies traded that it would not have chosen. While the ladder's proof is not whole it says UNPROVED. With no choice kept, or one that cannot be read, it says so. No order is changed, held or added, and nothing goes to his phone for it.
  The choice is weather_choice.json in the desk's folder, written nightly by the lab, with the keys best (a kind and its strategies) and proved.
  Seen failing: 2 January 2027, on main at 0aef068b3, by test: no such note is kept.
  Done when: the named test finds the kind, the two strategies named for it and the one that would not have traded, then the words for no choice and for a torn one, the orders the same each time.
  For the builder: the title starts with feat.
  {id: money-round-writes-whom-the-weather-would-choose; outcome: ag; goal: AG; files: desk/rounds.py, tests/unit/test_rounds_weather_choice.py; after: money-paper-trade-carries-the-weather-of-its-round; evidence: his-2027-01-02; check: tests/unit/test_rounds_weather_choice.py::test_each_round_writes_down_whom_the_weather_would_choose_and_moves_no_order;
      row: RB-1118;
      priority: normal;
      risk: money;
      size: M;
      model: sonnet}
