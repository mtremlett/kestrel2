- [x] **Each night every strategy is asked for its signals, and one that fires nothing or crashes three nights running is red by name**
      {id: grid-nightly-emission-smoke; files: lab/emission.py, manifest/grid.toml, tests/unit/test_lab_emission.py; check: tests/unit/test_lab_emission.py::test_a_strategy_silent_or_crashing_three_nights_running_is_red_by_name}
