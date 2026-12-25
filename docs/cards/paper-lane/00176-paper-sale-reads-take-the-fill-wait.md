- [x] **Every account read a sale makes while it goes is given the order's own wait, so one slow gateway no longer fails a sale that is still going through**
      {id: paper-sale-reads-take-the-fill-wait; files: desk/placing.py, tests/unit/test_placing.py; check: tests/unit/test_placing.py::test_every_account_read_a_sale_makes_is_given_the_orders_own_fill_wait}
