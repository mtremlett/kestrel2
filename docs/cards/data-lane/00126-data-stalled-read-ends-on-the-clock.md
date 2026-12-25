- [x] **A read of the store that stalls ends within its own limit and says what it waited on, so one stuck read never holds EPON, the greenkeeper and the quality job together**
      {id: data-stalled-read-ends-on-the-clock; files: desk/bars.py, tests/unit/test_bars.py; check: tests/unit/test_bars.py::test_a_read_blocked_before_its_first_step_ends_within_its_limit_and_names_its_line}
