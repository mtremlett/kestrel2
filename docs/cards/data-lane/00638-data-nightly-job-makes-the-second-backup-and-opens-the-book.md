- [ ] **The nightly backup job also makes the second copy of the money records and opens the desk book from it** Root-blocker row RB-1329: the second copy and its drill were ordered (DQ-05, DQ-09), built, and never started by anything. Part of the desk's machinery he wants whole by Monday 4 January.
  Must be true: each run of the nightly backup, once its own copy is restored whole, copies the money records to their two places and checks both by their hashes. Where the restore drill is due, as the module itself judges, the newest second copy is restored and the book opened from it: holdings, cash, stops and halts. A copy that differs, or from which no book opens, ends the job in failure by name, and no drill is written down. What the job does today stays as it is.
  Left alone: the module that makes the second copy, which is only called, how many copies are kept, and every record.
  Seen failing: 2 January 2027, on main at 0aef068b3, by test: the job ends well and no second copy exists.
  Done when: the named test runs the job's own command on a made-up data folder: the second copy is there, its book holds the shares bought less those sold, the drill is dated; then a ledger no book can read ends the job in failure with no drill dated.
  For the builder: the title starts with feat. Tried on main and green in about six lines.
  {id: data-nightly-job-makes-the-second-backup-and-opens-the-book; outcome: fl; goal: FL; files: desk/snapshot.py, tests/unit/test_snapshot.py, tests/unit/test_snapshot_records_kept_twice.py; evidence: his-2027-01-02; check: tests/unit/test_snapshot_records_kept_twice.py::test_the_nightly_job_makes_the_second_copy_and_opens_the_book_from_it;
      row: RB-1329;
      priority: urgent;
      risk: money;
      size: S;
      model: sonnet}
