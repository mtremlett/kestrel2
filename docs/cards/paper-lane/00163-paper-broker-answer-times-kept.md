- [x] **Every answer from the paper broker is timed, and a call slower than half its time limit is named before it ever times out**
      {id: paper-broker-answer-times-kept; files: desk/paper.py, tests/unit/test_paper.py; check: tests/unit/test_paper.py::test_a_broker_call_slower_than_half_its_limit_is_named_with_its_time_and_a_quick_one_is_not}
