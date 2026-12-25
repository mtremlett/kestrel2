- [x] **A morning with no order test since the last trading day stops buying until one has run, so the desk never buys through an order path nobody has tried**
      {id: paper-stale-order-test-halts-buying; files: desk/command.py, tests/unit/test_command.py; check: tests/unit/test_command.py::test_a_preflight_with_a_stale_order_test_halts_buying_until_one_has_run}
