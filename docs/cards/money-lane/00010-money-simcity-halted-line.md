- [x] **SimCity plays a line halted mid-day: its orders rest unfilled and nothing is counted as done**
      {id: money-simcity-halted-line; after: money-simcity-more-worlds; files: desk/simcity_world.py, tests/unit/test_simcity.py; check: tests/unit/test_simcity.py::test_a_line_halted_for_an_hour_gets_no_order_fill_or_stop_move_until_it_trades_again}
