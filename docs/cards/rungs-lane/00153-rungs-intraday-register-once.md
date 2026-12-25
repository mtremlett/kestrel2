- [x] Set INTRADAY never starts its register of trials again while a table from an earlier run stands, so its luck count
      {id: rungs-intraday-register-once; files: lab/intraday.py, tests/unit/test_lab_intraday.py; check: tests/unit/test_lab_intraday.py::test_a_missing_register_beside_an_earlier_table_is_refused_never_begun_again}
