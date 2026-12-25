- [x] **A nightly data check left red is checked again by the next pass, so one silent night at the broker does not cost a trading day**
      {id: data-red-quality-record-checked-again; files: desk/quality.py, tests/unit/test_quality_record.py; check: tests/unit/test_quality_record.py::test_a_record_left_red_by_a_silent_broker_is_checked_again_by_the_next_pass_and_a_wrong_close_stays_red}
