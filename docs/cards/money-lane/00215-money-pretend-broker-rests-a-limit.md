- [x] **The pretend broker fills a limit order only at or better than its price, leaves it resting otherwise, and lets a cancel take it away**
      {id: money-pretend-broker-rests-a-limit; after: money-order-carries-a-limit-price; files: desk/broker.py, tests/unit/test_broker.py; check: tests/unit/test_broker.py::test_a_limit_order_fills_at_its_price_rests_short_of_it_and_is_cancelled}
