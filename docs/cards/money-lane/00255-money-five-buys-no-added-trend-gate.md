- [x] **No buy of the five is refused for its market's index under its 200-day average, nor for its own line's 200-day unless its rule names that filter**
      {id: money-five-buys-no-added-trend-gate; files: desk/trend.py, desk/day_send.py, desk/day.py, tests/unit/test_trend.py, tests/unit/test_day_send.py; check: tests/unit/test_trend.py::test_a_buy_by_the_five_under_a_falling_index_is_sent}
