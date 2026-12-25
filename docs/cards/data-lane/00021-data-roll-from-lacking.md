- [x] **The keeper's five-minute round never touches the long database**
      {id: data-roll-from-lacking; files: desk/keeper_live.py, desk/bars.py, desk/bars_schema.py, tests/unit/test_keeper_live.py, tests/unit/test_bars.py; check: tests/unit/test_keeper_live.py::test_the_roll_copies_from_the_oldest_day_the_long_database_lacks}
      {id: data-round-no-roll; after: data-roll-from-lacking; files: desk/keeper.py, tests/unit/test_keeper_round_lock.py, tests/unit/test_keeper_roll.py; check: tests/unit/test_keeper_round_lock.py::test_a_held_lock_on_the_long_database_never_stops_a_keeper_round}
