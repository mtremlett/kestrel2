- [ ] **Each market weather is read and kept at least four times in its trading day** NORTH_STAR S6, RB-1118: today one reading a day is kept, after the close. Called by the roll that runs every few minutes.
  Must be true: while London or New York trades, the roll keeps a reading of that market about once an hour: the moment, the market and the kind (up, down, choppy, high swing, warming), by the desk's one rule, from the closes before the day and the index line's newest five-minute price. With no price in the last half hour the kind is the words not read. A shut market gets no row. A row, once written, is never changed.
  The file is rounds.jsonl in the weather's folder, a row each, with the keys at, market (LSE or US) and kind; later cards read it. London's index line is ISF, New York's SPY. Left alone: the daily rows, every order, and the roll's own work: a failure here is told as a miss of the roll and stops none of it. An index line the store does not hold is said, never an error.
  Seen failing: 2 January 2027, on main at 0aef068b3, by test: nothing is kept while a market trades.
  Done when: the named test lives a day of rolls: four to eight readings a market, none outside its hours, and the last of New York high swing once its price halves.
  For the builder: the title starts with feat. Tried on main and green.
  {id: data-weather-of-each-market-read-through-its-day; outcome: ag; goal: AG; files: desk/weather.py, desk/keeper.py, tests/unit/test_keeper_weather_rounds.py; evidence: his-2027-01-02; check: tests/unit/test_keeper_weather_rounds.py::test_each_markets_weather_is_kept_at_least_four_times_in_its_trading_day;
      row: RB-1118;
      priority: high;
      risk: code;
      size: M;
      model: sonnet}
