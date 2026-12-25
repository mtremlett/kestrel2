- [x] A gap that jumps the stop is judged at `book.collect` by `orders.gapped` (STP-10; split from money-time-gaps by
      {id: money-gapped-collect; waits: 2026-11-29; after: paper-collect-callers; files: desk/orders.py, tests/unit/test_orders.py, desk/simcity_checks.py,
      tests/unit/test_simcity.py, tests/unit/test_simcity_gaps.py, desk/book.py, tests/unit/test_book.py; check: tests/unit/test_simcity_gaps.py::test_a_gap_past_the_stop_is_judged_at_collect_against_the_loss_limit}
