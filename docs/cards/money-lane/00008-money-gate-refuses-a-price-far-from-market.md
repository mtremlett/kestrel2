- [x] **The pre-trade gate refuses an order whose price is far from its line's latest broker price**
      {id: money-gate-refuses-a-price-far-from-market; files: desk/orders.py, tests/unit/test_orders.py; check: tests/unit/test_orders.py::test_an_order_sized_on_a_price_far_from_its_lines_latest_is_refused_by_name_and_a_near_one_goes}
