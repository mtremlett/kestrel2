- [x] **The tickets' own funds have their prices with dividends in refreshed before they are called final** Part of RB-1215. The tickets are judged on each fund's copy with dividends in, yet the night says the tickets' lines are final before any of those copies has been asked for. The copies of the tickets' own lines come first, the others follow as they do now, and none is asked twice. The row's proof from one real night's log is not part of this card.
  Must be true: when the night says the tickets' lines are final, their copies with dividends in have been refreshed with the checks they pass today, and a line whose copy was refused is named as not final.
  Seen failing: on 30 Dec 2026 the night ran over five hours, and on main the copies with dividends in are still asked only after every line of the night has been refreshed.
  Done when: the named test shows a ticket fund's copy asked before any other line of the night and before the final line is said, each copy asked once, and a refused copy named as not final.
  {id: data-night-tickets-copies-with-dividends-first; outcome: fl; goal: FL; files: lab/universe.py, lab/universe_broker.py, tests/unit/test_lab_universe_tickets_copies.py; evidence: records-2026-12-30; check: tests/unit/test_lab_universe_tickets_copies.py::test_the_tickets_copies_with_dividends_are_refreshed_before_they_are_called_final;
      row: RB-1215;
      priority: normal;
      risk: code;
      size: M;
      model: sonnet}
