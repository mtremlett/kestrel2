- [x] **A daily or intraday history question waits long enough to hear IBKR's answer, and one late line never costs the lines after it**
      {id: data-history-answer-heard; files: desk/history.py, tests/unit/test_history.py; check: tests/unit/test_history.py::test_an_answer_at_thirty_seconds_is_kept_and_a_silent_line_costs_no_other_line}
