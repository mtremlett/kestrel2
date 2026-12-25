- [x] **Every five-minute order is traced from signal to fill: before it is sent, the desk keeps the bar its signal read and that bar's close**
      {id: money-intraday-chain-kept; files: desk/bar_rounds.py, desk/book.py, tests/unit/test_bar_rounds.py; check: tests/unit/test_bar_rounds.py::test_an_intraday_order_keeps_its_chain_with_the_bar_it_read_before_it_is_sent}
