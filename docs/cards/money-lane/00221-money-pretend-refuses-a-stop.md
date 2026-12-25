- [x] **The pretend broker can refuse the stop a buy asks for, leaving the shares held with no stop**
      {id: money-pretend-refuses-a-stop; files: desk/broker.py, tests/unit/test_broker.py; check: tests/unit/test_broker.py::test_a_refused_stop_leaves_the_shares_held_with_no_stop_resting_and_other_buys_keep_theirs}
