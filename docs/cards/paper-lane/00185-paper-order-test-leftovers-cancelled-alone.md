- [x] **The order tests' cancel of their own leftover orders can be run by itself, selling nothing**
      {id: paper-order-test-leftovers-cancelled-alone; files: desk/conformance_parts.py, tests/unit/test_conformance_settle.py; check: tests/unit/test_conformance_settle.py::test_leftover_orders_are_cancelled_alone_and_nothing_is_sold}
