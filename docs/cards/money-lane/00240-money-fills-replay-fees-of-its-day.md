- [x] **A buy made before the London fees changed is checked against the fees of its own day**
      {id: money-fills-replay-fees-of-its-day; files: desk/simcity_fills.py, desk/orders.py, desk/orders_parts.py, tests/unit/test_simcity_fills.py; check: tests/unit/test_simcity_fills.py::test_a_buy_sized_under_an_earlier_fee_schedule_replays_under_the_fees_of_its_day}
