- [x] **A buy filled at a price in the wrong unit never moves its stop to match, and its line is named**
      {id: money-fill-price-unit-never-sets-stop; files: desk/restop.py, tests/unit/test_restop.py; check: tests/unit/test_restop.py::test_a_fill_a_hundred_times_the_last_close_never_sets_its_stop}
