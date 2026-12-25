- [x] **A job's record older than its cadence is NOT READY in the morning's pre-flight, never a pass** (GOV-13 OPS-04)
      {id: paper-preflight-refuses-a-stale-record; files: desk/command.py, tests/unit/test_command.py; check: tests/unit/test_command.py::test_a_deep_or_quality_record_older_than_its_cadence_is_not_ready_with_its_age_and_a_fresh_one_passes}
