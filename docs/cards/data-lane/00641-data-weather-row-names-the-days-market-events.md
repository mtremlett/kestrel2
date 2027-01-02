- [ ] **Each day's weather row names the day's known market events and the next session's** Root-blocker row RB-1325, first of two; he asked on 2 January whether the built check for big event days could feed the market weather.
  Must be true: beside the weather, and never mixed into it, each new daily row says the known events of its own day and of the next day either market opens: a central bank's decision or an index rebalance, each after its market. They come from the desk's calendar of dates known beforehand. A plain day is blank. A year whose dates are not kept says not known, never blank.
  The two keys are events and events_next. Left alone: the unused limit on buying into such a day, which is switched on or taken away only once strategies' results on such days are seen; every order; rows kept already.
  Seen failing: 2 January 2027, on main at 0aef068b3, by test: the day's row names no event.
  Done when: the named test finds the Federal Reserve's day, the Bank of England's and the rebalance each told on its day and on the session before, and a year with no kept dates said so.
  For the builder: the title starts with feat. Tried on main and green.
  {id: data-weather-row-names-the-days-market-events; outcome: ag; goal: AG; files: desk/weather.py, tests/unit/test_weather_events.py; after: data-weather-of-each-market-read-through-its-day; evidence: his-2027-01-02; check: tests/unit/test_weather_events.py::test_each_days_weather_row_names_its_own_events_and_the_next_sessions;
      row: RB-1325;
      priority: normal;
      risk: code;
      size: S;
      model: sonnet}
