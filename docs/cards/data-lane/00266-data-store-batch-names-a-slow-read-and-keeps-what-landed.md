- [ ] **A price store batch that hits a slow read says which read it was and keeps what it had landed** (root-blocker row 1250 (RB-1250))
      The next step of piece 1, the price jobs that fail every day.
      Must be true: a read of the held prices that passes its time is named in the batch's words, with the share when it was for one share. The words are READ NOT FINISHED: followed by "the newest bars held", "the first bars held", "the kept missing day of" with the share and bar size, or "the newest bars held after the batch's writes". When the first bars held or a kept missing day cannot be read, the batch still asks for its prices, and the kept missing day stays owed. When the last read fails, the batch's record of what it landed is still written.
      Seen failing: on 31 Dec 2026 at 13:09 a read of the live prices passed 120 seconds and the store batch was lost, and the log did not say which read.
      Done when: a test times out each of those four reads in turn, and each time the batch names the read and keeps what it had landed.
      {id: data-store-batch-names-a-slow-read-and-keeps-what-landed; outcome: fl; goal: FL; files: desk/store_fill.py, tests/unit/test_store_fill_read_limit.py; evidence: job-greenkeeper; check: tests/unit/test_store_fill_read_limit.py::test_each_read_out_of_time_is_named_and_what_the_batch_landed_is_kept;
      row: RB-1250;
      priority: normal;
      risk: code;
      size: S;
      model: sonnet}
