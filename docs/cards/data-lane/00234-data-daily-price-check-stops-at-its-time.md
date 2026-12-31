- [x] **The daily price check stops asking the broker at its own time and names every line it did not reach** STALL, root-blocker row 1211 (RB-1211): a slow broker must not run the hourly price-care job until it is killed.
      Must be true: the daily price check has a time limit of its own that leaves the rest of the hourly job room to run; past it no further line is asked, and every line not asked is named in the record, which then reads red and never green. The lines it does ask are judged exactly as today.
      Seen failing: on 30 December 2026 the brief's red records show the hourly price-care job failed 3 times in 24 hours, the last with no end after 3300 seconds, and the daily price check inside it asks the broker about every line with no time limit.
      Done when: the named test gives twenty lines a broker that takes five minutes an answer, and reads that asking stops within the quality run's own length and that each line not asked is named as not asked.
      {id: data-daily-price-check-stops-at-its-time; outcome: fl; goal: FL; files: desk/quality.py, tests/unit/test_quality_record_time.py; evidence: job-greenkeeper; check: tests/unit/test_quality_record_time.py::test_the_daily_price_check_stops_at_its_time_and_names_the_lines_not_asked;
      row: RB-1211;
      priority: normal;
      risk: code;
      size: S;
      model: sonnet}
