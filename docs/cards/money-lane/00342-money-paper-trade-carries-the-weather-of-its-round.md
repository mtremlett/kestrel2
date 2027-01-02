- [ ] **Every paper trade is kept with the weather read at its round, and no order moves for it** NORTH_STAR S6, RB-1118.
  Must be true: after a round's orders, each that filled any shares gets one row: its order id, the kind of weather of its own market in the newest reading at or before the round, and that reading's moment. With none kept the kind is the words not read. Nothing about any order is changed, held or added, and a weather file that cannot be read is told and stops no order.
  The file is trade_weather.csv in the desk's folder, a heading and then order id, kind, moment. The readings are in rounds.jsonl in the weather's folder beside the live prices, each with the keys at, market and kind.
  Seen failing: 2 January 2027, on main at 0aef068b3, by test: a filled order carries no weather.
  Done when: the named test finds the bought order with London's reading before the round, never New York's nor a later one, no row for a refused order, and the orders the same.
  For the builder: the title starts with feat. Order code: write after the orders are done and kept.
  {id: money-paper-trade-carries-the-weather-of-its-round; outcome: ag; goal: AG; files: desk/rounds.py, tests/unit/test_rounds_weather.py; after: data-weather-of-each-market-read-through-its-day; evidence: his-2027-01-02; check: tests/unit/test_rounds_weather.py::test_every_paper_trade_is_kept_with_the_weather_read_at_its_round;
      row: RB-1118;
      priority: normal;
      risk: money;
      size: M;
      model: sonnet}
