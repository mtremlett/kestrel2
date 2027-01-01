- [x] **URGENT The review of a trade closed today asks for the next day's bars only once that line's market has shut and its closes are due** Root-blocker row RB-1001, its second point.
  Must be true: the evening step finds the line's market from the instrument master, and looks at that market's auction and the time its closes are due, before it asks the price door for anything. Until then the door is not asked about the next day at all, so no trouble is noted for a market whose bars are not yet due. Once the line's market is past that time the door is asked as today. A line the master does not list has no saved bars, so it waits as today. What is said, its name, once only, and a sale of an earlier day being told late all stay as they are.
  Seen failing: 1 January 2027, on main at 219a82f06, a trade sold on a Monday morning made the step note, with London still open, "trouble LSE not readied" and "trouble US not readied" against the Tuesday. Trouble is kept once a day, so that early note also hides a real one on the Tuesday.
  Done when: the named test, through the desk's own step and its real price door, finds no note for the next day and no question about it while London is open, and finds the question asked once London has shut.
  Not here: after London has shut and before New York has, the door, asked for the next day, still notes New York as not readied. That note is made in the price door, in another module, and is a piece of its own.
  For the builder: the same look at the market's hours already stands further down the loop: move it up, do not write it twice. The module had repeated fixes, so the title starts with feat and the file ends no longer than it began: fold inside it. The lane's notes are at their line limit: fold an old entry when adding one. Small, about ten to fifteen of the builder's minutes.
  {id: paper-running-reviews-wait-for-the-lines-market; outcome: fl; goal: enabler; files: desk/running_reviews.py, tests/unit/test_running_reviews_market_open.py; evidence: records-2027-01-01; check: tests/unit/test_running_reviews_market_open.py::test_running_reviews_ask_for_the_next_days_bars_only_after_the_lines_market_has_shut;
      row: RB-1001;
      priority: urgent;
      risk: code;
      size: S;
      model: sonnet}
