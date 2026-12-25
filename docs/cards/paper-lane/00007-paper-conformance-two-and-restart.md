- [x] **The order test works two tickers at once, restarts halfway and sends one order twice**
      {id: paper-conformance-two-and-restart; after: paper-conformance-varied; files: desk/conformance.py, desk/conformance_parts.py, tests/unit/test_conformance.py; check: tests/unit/test_conformance.py::test_a_restart_at_any_step_and_a_repeated_send_leave_one_share_and_its_stop}
