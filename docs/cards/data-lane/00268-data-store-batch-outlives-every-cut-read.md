- [x] **URGENT A store batch outlives a read cut inside a page, a roll or the missing dailies, and names the line** root-blocker row 1250 (RB-1250). Plan page DATA piece 1, the price jobs that fail every day.
  Must be true: when a read of a price store runs out of its time while a batch checks what a page's moments already hold, vouches a page against the daily bars, rolls a line or brings missing daily bars, the batch lives. It says FAULT and names the line. What other pages, rolls and lines landed is kept, with the notes and the batch's record row. A page whose read was cut writes nothing and is asked again. A roll cut stays owed and the other rolls go on. A daily walk cut moves its mark past no day it did not ask, and the other lines are walked. No bar is written unvouched and none is deleted.
  Seen failing: 1 January 2027, on main, each of the four reads cut in turn ends the whole batch, because the store's own wait error is not the time-out the batch already catches.
  Done when: the named test cuts each of the four in turn and finds the line named, what landed kept, and the cut work still owed.
  Replaces data-store-fill-outlives-a-read-cut-inside-a-page-a-roll-or-the-dailies. That box was set aside because the failing path runs through the module that writes and rolls the broker's bars, which it did not claim; this one claims it. Title the change feat: these modules were mended often, so fold or cut inside each as you add, and keep the words for a cut read in the store's words module.
  {id: data-store-batch-outlives-every-cut-read; outcome: fl; goal: FL; files: desk/store_fill.py, desk/store_words.py, desk/backfill.py, desk/history_write.py, tests/unit/test_store_fill_cut_reads.py; evidence: job-store-hot; check: tests/unit/test_store_fill_cut_reads.py::test_store_fill_outlives_a_read_cut_inside_a_page_a_roll_or_the_dailies;
      row: RB-1250;
      priority: urgent;
      risk: code;
      size: L;
      model: haiku}
