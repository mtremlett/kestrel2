- [x] **An order says whether it is a market order or a limit at a price, and every order the desk sends today stays a market order**
      {id: money-order-carries-a-limit-price; files: desk/orders.py, tests/unit/test_orders.py; check: tests/unit/test_orders.py::test_an_order_is_a_market_order_or_a_limit_at_a_positive_price_and_a_price_of_zero_is_refused}
