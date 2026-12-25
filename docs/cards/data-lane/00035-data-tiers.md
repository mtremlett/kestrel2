- [x] A missing daily bar comes from the broker first, the archive filling only what it refuses (DAT-01 DAT-05)
      {id: data-tiers; files: desk/backfill.py, tests/unit/test_backfill.py; after: data-two-stores, money-epon-room; check: tests/unit/test_backfill.py::test_the_broker_first_the_archive_for_the_rest_a_second_run_nothing}
