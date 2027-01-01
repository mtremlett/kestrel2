- [ ] **URGENT The day's weather says which values are blank and keeps the last known beside them**
  Row RB-753.
  Must be true: each market day's weather row keeps, for each of the four macro series, the day's own value as known by its close (blank when not known, never filled from another day) and, in fields of its own, the newest value known by that close with the day it is of. The nightly roll's words say how many of the four the newest day lacks, and name them.
  Seen failing: 1 January 2027, every VIX and credit spread cell is blank while the roll's words say the weather was recorded. The cause is timing, not a key: the collector fetches these series each night, but a day's VIX, credit spread and three-month VIX are published the next day, so nothing dated that day is known by its close, and a row once written is never read again.
  For the builder: the row's existing four fields keep their meaning. Add a pair of fields per series, the series name ending _known and _day. Say the blanks through one function of the weather module that the keeper's roll step adds to its words; an empty weather file says nothing and raises nothing. Rows already written stay as they are. Title the change feat(data).
  Done when: the named test plants a series published a day late, runs the nightly roll, and finds the day's own value blank, the last known one beside it with its day, and the count of blanks in the roll's words.
  {id: data-weather-says-its-blank-values-beside-the-last-known; outcome: ag; goal: AG; files: desk/weather.py, desk/keeper.py, tests/unit/test_weather_latest_known.py; evidence: his-2026-12-25; check: tests/unit/test_weather_latest_known.py::test_weather_says_how_many_values_are_blank_and_keeps_the_last_known_with_its_day;
      row: RB-753;
      priority: urgent;
      risk: code;
      size: S;
      model: sonnet}
