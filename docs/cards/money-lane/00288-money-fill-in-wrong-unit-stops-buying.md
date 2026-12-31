- [ ] **A fill the broker gives in the wrong unit is booked silently: name it, and buy nothing after it**
  Root-blocker row RB-251. Plan of 31 December, item 7: December's fault 11, pence set against pounds, at the fill's door.
  Must be true: a fill the ledger has not held before is set beside the stop level kept as its buy went (a sale, beside its buy's). A price in another unit, by the store's one rule for that, halts buying, as a gapped stop does; the halt and the words told to him carry the order's id and the price. It is so whoever reads the fill first, a send or the book's check against the broker. The halt is one the operator lifts, and that fill is not named again. It fires only on a fill about a hundred times, or a hundredth, of its order's price. The fill is still booked as the broker told it, and named: the book must never disagree with the broker silently, and shares left out would be sold as a stranger's. Sales and stops go as ever. A fill with no level kept is booked as today. No size, stop or limit changes.
  An honest gap is kept out: the store's rule needs a price over sixty times the kept level, or under a sixtieth, and no gap at an open comes near that. A stop sold far under its level stays the gap rule's to judge. The stop pass moves the kept level with a split; only a sale made before that pass, on a split of over sixty to one, could be named wrongly.
  Seen failing: 31 December 2026, on main at 81737ef67, a share bought at 50, its fill given as 5000: booked, no halt, nothing told, the next buy free to go. The same at 0.50, and for a sale at either. The stop pass names such a buy later but halts nothing.
  Done when: the named test sees a right buy and sale pass unnamed and the next buy go; then a buy and a sale, each at a hundred times and a hundredth, halt buying by name, both fills in the ledger; then the same when the book's check reads the fill first.
  {id: money-fill-in-wrong-unit-stops-buying; outcome: fl; goal: FL; files: desk/book.py, tests/unit/test_book_fill_unit.py; evidence: his-2026-12-19; check: tests/unit/test_book_fill_unit.py::test_a_fill_told_in_the_wrong_unit_is_named_and_no_buy_follows_it;
      row: RB-251;
      priority: urgent;
      risk: money;
      size: S;
      model: opus}
