- [x] **The risk gate says when the next order may go, so no more than ten leave the desk in a rolling minute**
      {id: money-risk-rate-wait-answer; files: desk/risk.py, tests/unit/test_risk.py; check: tests/unit/test_risk.py::test_the_eleventh_order_in_a_rolling_minute_is_told_to_wait_until_the_first_leaves_it}
