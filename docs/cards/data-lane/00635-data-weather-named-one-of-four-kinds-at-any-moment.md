- [x] **The desk names a market's weather as up, down, choppy or high swing at any moment, from prices known then**
      This is owed piece S6-1, the first step of weather read several times a day. Part of RB-1118. The rounds that read and keep it come next.
      Must be true: given a market's daily prices and its price at this moment, the desk names one of up, down, choppy or high swing, or says it is still warming up; nothing dated that day or later in the daily prices changes the answer; the names follow the same rule the ladder uses today.
      Seen failing: on 2 January 2027 the desk's own weather reading gives volatility, trend and breadth figures only, and cannot name any of the four kinds.
      Done when: the test shows each of the four kinds named at the right moment on planted prices, warming up on a short history, and the same answer with and without the later days.
      For the builder: the new test names the call to add; carry over the four-kind rule the ladder already uses, written as the desk's own so that the desk takes nothing from the ladder's side and holds no copied body. A later card makes the ladder read this one. Nothing trades on it. goal: enabler.
      {id: data-weather-named-one-of-four-kinds-at-any-moment; outcome: ag; goal: enabler; files: desk/weather.py, tests/unit/test_weather_kinds.py; evidence: his-2026-12-28; check: tests/unit/test_weather_kinds.py::test_the_desk_names_one_of_four_kinds_at_any_moment_from_prices_known_then;
      row: RB-1118;
      priority: normal;
      risk: code;
      size: S;
      model: sonnet}
