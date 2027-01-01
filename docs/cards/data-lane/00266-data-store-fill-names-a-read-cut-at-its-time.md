- [ ] **URGENT A store batch outlives a read of the live prices that runs out of time, and names it** Root-blocker row RB-1250.
  Must be true: when one of the batch's own reads of the two price stores runs out of its time, the batch does not die of it. Its words say FAULT, that a store read was cut, and which: "newest bars" for the look at what is held, "first bars" for the look at how far back it is held, and "hole" with the venue, symbol and timeframe for an earlier hole checked again. What had landed by then is kept: the bars, the notes and the batch's own record row.
  What follows each cut: the first look at the newest bars, nothing is asked and the notes are kept as they were; the look after the daily bars, the batch goes on with the look before them or ends, its daily marks kept; the first bars, no older history is asked in this batch and the newest bars are; a hole checked again, it stays owed; the look after the batch, the record row is still written with the bars it landed. The hole search already says it was cut, and stays as it is.
  Unchanged: the time a read is given, the pages asked, the order of the asks, what is refused or unvouched. The cut is always said as a FAULT, so the job is still marked as failed by it. No bar is deleted.
  Seen failing: 31 December 2026 the store job lost its batch to a read of the live prices that the log does not name. On 1 January 2027, on main at 0b5eb4e2d, each of the five reads cut in turn ends the batch with no name.
  Done when: the named test cuts each of the five in turn and finds it named, with what landed kept.
  For the builder: the title starts with fix. This module has been mended three times in two days, and the churn guard refuses a further mend that leaves it longer than it was found: put the words for a cut read in the store's words module, and fold or cut inside the fill module as you add. One small helper that makes a read and answers a stand-in when it is cut serves all five. Small, about a quarter of an hour.
  {id: data-store-fill-names-a-read-cut-at-its-time; outcome: fl; goal: FL; files: desk/store_fill.py, desk/store_words.py, tests/unit/test_store_fill_read_cut.py; evidence: job-store-hot; check: tests/unit/test_store_fill_read_cut.py::test_store_fill_names_a_read_cut_at_its_time_and_keeps_what_the_batch_landed;
      row: RB-1250;
      priority: urgent;
      risk: code;
      size: S;
      model: sonnet}
