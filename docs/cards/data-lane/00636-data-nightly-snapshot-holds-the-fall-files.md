- [x] **URGENT: each night's saved set keeps what he wrote after a big fall**
      root-blocker row 1293 (RB-1293). Urgent, because a restored desk would lose what he wrote.
      Must be true: each night's backup holds the three records of a big fall (its cause, his signature and his release), so a restored desk still knows all three.
      Seen failing: on 2 January 2027 two readers found the backup that runs each night keeps only the spreadsheet records and leaves all three out; the earlier mend went into a backup that nothing runs.
      Done when: the test takes a nightly backup of a desk holding the three records and finds each in it, word for word.
      {id: data-nightly-snapshot-holds-the-fall-files; outcome: fl; goal: FL; files: desk/snapshot.py, tests/unit/test_snapshot.py; evidence: records-2027-01-02; check: tests/unit/test_snapshot.py::test_the_nightly_snapshot_holds_the_cause_the_signature_and_the_release_of_a_fall;
      row: RB-1293;
      priority: urgent;
      risk: code;
      size: S;
      model: haiku}
