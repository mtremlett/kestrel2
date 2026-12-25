- [x] Small and illiquid trades: a trade whose expected gain is under twice its round-trip
      (SIZ-10, TRD-10). On main: the 1% cap in `orders.size` (`orders.traded_value`, `LIQUIDITY`, #1690) and in `orders.gate`, which takes `traded` (#1796), fed by `day._buy` (#1918), its check in test_day.py (#2580); the expected-gain flag (TRD-10) is the box money-thin-gain (`orders.thin`, #1891)
      {id: money-small; waits: 2026-11-29; after: paper-running-move; files: desk/orders.py, desk/day.py, tests/unit/test_orders.py,
      tests/unit/test_day.py, tests/unit/test_restop.py; check: tests/unit/test_day.py::test_a_buy_is_cut_to_one_percent_of_the_lines_twenty_day_traded_value}
