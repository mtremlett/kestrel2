- [x] **One refused cancel never loses the record of the orders that were cancelled**
      {id: money-refused-cancel-keeps-the-others; after: paper-refused-cancel-names-the-cancelled; files: desk/book_parts.py, tests/unit/test_book_retry.py; check: tests/unit/test_book_retry.py::test_a_refused_cancel_still_keeps_the_orders_that_were_cancelled}
