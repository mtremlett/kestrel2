- [x] **An order may carry a limit price, and the pretend broker fills it, leaves it resting or cancels it**
      {id: money-limit-order; files: desk/orders.py, desk/broker.py, tests/unit/test_broker.py; check: tests/unit/test_broker.py::test_a_limit_order_fills_at_its_price_rests_short_of_it_and_is_cancelled}
