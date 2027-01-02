- [x] **URGENT The night says by how much each day of a London copy not kept moved differently from the broker's price** Part of RB-1215.
  Must be true: where the night says a London fund's copy with dividends was not kept, each day it names carries beside it how far that day's move stood from the broker's, in parts of a hundred, up or down. Which copies are kept does not change, and the limit itself does not move.
  Seen failing: in the night of 31 December 2026 the tickets' lines ISF, VUSA and IDTL were not final because their copies were not kept. The log named the days and no size, so nobody could tell a difference of rounding from a wrong price. NVDA and MSTR, not final that night too, were missed by the broker, and the second ask for such a line landed afterwards.
  Done when: the named test refuses a made-up copy with one day below and one day above the broker's price and finds each day's size beside its date.
  {id: data-night-says-how-far-a-london-dividend-price-moved; outcome: fl; goal: FL; files: lab/universe_london.py, tests/unit/test_lab_universe_london_sizes.py; evidence: records-2026-12-31; check: tests/unit/test_lab_universe_london_sizes.py::test_a_copy_not_kept_says_how_far_each_day_moved_from_the_brokers_price;
      row: RB-1215;
      priority: urgent;
      risk: code;
      size: S;
      model: sonnet}
