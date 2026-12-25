- [x] **The pretend broker keeps a line's stop on the shares it guards when shares beside it are sold**
      {id: money-stranger-sale-keeps-stop; files: desk/broker.py, tests/unit/test_broker.py; check: tests/unit/test_broker.py::test_a_sale_of_shares_beside_the_stop_leaves_the_stop_on_the_shares_it_guards}
