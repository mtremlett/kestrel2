- [x] **A zoo holding whose stop is gone from the broker is given its stop back, so every held paper position stays covered if the desk's computer dies**
      {id: paper-zoo-stop-gone-is-put-back; files: desk/running_parts.py, tests/unit/test_running.py; check: tests/unit/test_running.py::test_a_held_zoo_line_whose_stop_is_gone_is_given_its_stop_back}
