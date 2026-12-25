- [x] **The nightly data check reads both price databases, so a week missing in the middle of a line's older short bars reads red**
      {id: data-quality-reads-holes-in-both-databases; files: desk/quality.py, tests/unit/test_quality.py; check: tests/unit/test_quality.py::test_a_week_missing_mid_history_in_the_long_databases_one_minute_bars_reads_red_naming_its_first_session}
