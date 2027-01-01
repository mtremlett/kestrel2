- [ ] **URGENT Any store step of a fill batch that runs out of time, reading or writing, is named and asked again, and never ends the batch** Part of RB-1250. Plan page DATA piece 1, the price jobs that fail every day. The last two mends caught this one place and one kind of error at a time, so this one catches both kinds of running out of time in one shared place.
  Must be true: whichever store step of a batch runs out of time, and in either of the two ways the store reports it, the batch lives and says FAULT naming the line. A page whose write ran out of time is not counted as landed or as refused, and is asked again. What other lines landed is kept. A new store step in the fill joins the named test.
  Seen failing: 1 January 2027, on main: a page whose write runs out of time is noted as refused by the writer and marked as asked, with no FAULT said; and the second kind of time-out, met while a page is checked or while missing daily bars are brought, ends the whole batch.
  Done when: the named test cuts each store step of a batch in turn, in both ways, and each time finds the line named, the other line's work kept, and the cut page asked again.
  Title the change feat: these modules were mended often, so fold or cut inside each as you add, and keep the words for a cut step in the store's words module.
  {id: data-store-fill-every-store-step-cut-in-one-place; outcome: fl; goal: FL; files: desk/store_fill.py, desk/store_words.py, desk/backfill.py, tests/unit/test_store_fill_every_cut.py; evidence: job-store-hot; check: tests/unit/test_store_fill_every_cut.py::test_every_store_step_cut_either_way_is_named_and_asked_again;
      row: RB-1250;
      priority: urgent;
      risk: code;
      size: M;
      model: haiku}
