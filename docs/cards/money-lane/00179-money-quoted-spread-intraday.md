- [x] **A trade made and closed inside one day can be charged its share's own real spread, as IBKR quoted it, instead of one guess for every line**
      {id: money-quoted-spread-intraday; files: desk/orders.py, desk/orders_parts.py, tests/unit/test_orders.py; check: tests/unit/test_orders.py::test_an_intraday_trade_pays_its_lines_own_quoted_spread_and_a_line_without_one_is_refused}
