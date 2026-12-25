- [x] **The pretend broker can answer a line's order late, so SimCity can be drilled with a slow broker**
      {id: money-simcity-lagging-broker; files: desk/broker.py, tests/unit/test_broker.py; check: tests/unit/test_broker.py::test_a_lagging_line_answers_working_at_once_and_fills_at_its_next_market_and_no_other_line_lags}
