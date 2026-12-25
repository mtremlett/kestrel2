- [x] **A run whose last read timed out leaves its own book as the broker's fills say, so the next run begins**
      {id: paper-conformance-own-book-follows-fills; files: desk/conformance.py, tests/unit/test_conformance.py; check: tests/unit/test_conformance.py::test_an_own_book_share_the_broker_sold_is_settled_from_its_fills_and_the_run_begins}
