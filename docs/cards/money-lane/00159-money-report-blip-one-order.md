- [x] **A gateway blip while the desk asks the broker about an order ends that order's send, never the paper day**
      {id: money-report-blip-one-order; files: desk/book.py, tests/unit/test_book.py; check: tests/unit/test_book.py::test_a_link_lost_while_asking_an_orders_report_ends_that_send_and_the_next_order_goes}
