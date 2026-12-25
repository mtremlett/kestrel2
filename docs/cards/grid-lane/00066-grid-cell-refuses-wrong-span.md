- [x] **A cell of an intraday span never runs on daily bars** (BT-04)
      {id: grid-cell-refuses-wrong-span; files: lab/cell.py, tests/unit/test_lab_cell.py; check: tests/unit/test_lab_cell.py::test_an_hourly_cell_given_daily_bars_is_refused_by_name}
