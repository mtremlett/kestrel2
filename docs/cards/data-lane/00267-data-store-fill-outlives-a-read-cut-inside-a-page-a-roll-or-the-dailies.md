- [ ] **URGENT A store batch outlives a read cut inside a page, a roll or the missing dailies, and names the line** Root-blocker row RB-1250.
  Must be true: when a read of a price store runs out of its time while the batch checks what a page's moments already hold, while it vouches a page against the daily bars, while it rolls a line, or while it brings missing daily bars, the batch does not die of it. Its words say FAULT and name the line whose read was cut. What the other pages, rolls and lines landed is kept, with the notes and the batch's own record row.
  What follows each cut: a page whose held or vouching read was cut writes nothing at all, and its ask is not marked as done, so it is asked again; a roll cut is left owed and the other rolls go on; a line's daily walk cut keeps what was already written, moves its walk mark past no day it did not ask, and the other lines are walked.
  Unchanged: the time a read is given, the pages asked, the order of the asks, what is refused or unvouched. No bar is written unvouched and none is deleted. A cut is always said as a FAULT, so the job is still marked as failed by it.
  Seen failing: 1 January 2027, on main at c5699f290, each of the four reads cut in turn ends the batch: the bounded reader raises its own store-wait error, which is not the time-out error the batch already catches.
  Done when: the named test cuts each of the four in turn and finds the line named and what landed kept.
  For the builder: the title starts with feat. These modules were mended several times lately and the churn guard's second half refuses a further mend titled as a fix that leaves such a module longer than it was found: fold or cut inside each as you add, and keep the words for a cut read in the store's words module. The lane's notes are at their line limit: fold an old entry when adding one. Small, about a quarter of an hour.
  {id: data-store-fill-outlives-a-read-cut-inside-a-page-a-roll-or-the-dailies; outcome: fl; goal: FL; files: desk/store_fill.py, desk/store_words.py, desk/backfill.py, tests/unit/test_store_fill_cut_reads.py; evidence: job-store-hot; check: tests/unit/test_store_fill_cut_reads.py::test_store_fill_outlives_a_read_cut_inside_a_page_a_roll_or_the_dailies;
      row: RB-1250;
      priority: urgent;
      risk: code;
      size: S;
      model: sonnet}
