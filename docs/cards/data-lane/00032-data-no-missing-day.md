- [x] No missing trading day: a line's gap on a day its venue traded (SPY 2022-09-28, ISF 2012-05-28 among
      {id: data-no-missing-day; files: desk/backfill.py, desk/venues.py, tests/unit/test_backfill.py, tests/unit/test_venues*.py; after: data-monitor; check: tests/unit/test_backfill.py::test_a_planted_missing_traded_day_is_filled_and_a_named_holiday_stays_empty}
