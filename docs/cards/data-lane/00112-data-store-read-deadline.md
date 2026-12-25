- [x] **A store read that cannot finish names itself and ends, never hanging its job until the runner kills it**
      {id: data-store-read-deadline; files: desk/bars.py, desk/bars_parts.py, tests/unit/test_bars.py; check: tests/unit/test_bars.py::test_a_store_read_past_its_deadline_raises_storewait_naming_the_line}
