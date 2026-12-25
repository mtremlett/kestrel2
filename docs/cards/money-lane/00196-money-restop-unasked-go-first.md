- [x] **A stop the broker was never asked about because it was silent is asked first at the next step, so no line's stop starves all day**
      {id: money-restop-unasked-go-first; files: desk/restop.py, tests/unit/test_rounds_restop.py; check: tests/unit/test_rounds_restop.py::test_a_line_left_unasked_by_a_silent_broker_is_asked_first_at_the_next_step}
