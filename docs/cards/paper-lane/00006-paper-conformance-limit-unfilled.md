- [x] **The order test sends limit orders, one of which never fills**
      {id: paper-conformance-limit-unfilled; after: paper-conformance-varied, money-limit-order; files: desk/conformance.py, desk/conformance_parts.py, tests/unit/test_conformance.py; check: tests/unit/test_conformance.py::test_a_limit_that_cannot_fill_is_cancelled_and_seen_gone}
