- [ ] **One command asks the broker again for every share or fund day of the last 30 that came from a free source, and keeps the broker's price where it gives one** Part of RB-1181. The broker comes first for every daily price, and since 14 December tens of thousands of days were taken from free archives without the broker being asked; the fixes so far stop new ones and leave those standing.
  Must be true: each held share or fund with a free-source day in the last 30 is asked once, for that stretch, in one command; a day the broker gives takes the free one's place, judged by the same checks as any price entering the store, with the old value kept; a day it does not give keeps its row, is named with the broker's own words and that reason is kept; nothing is deleted, older days and the broker's own days are not asked, and a second run asks no day already settled.
  Seen failing: on 29 December the US daily prices since 14 December held 43,831 free-archive days against 170 of the broker's, and nothing on the desk asks for those days again.
  Done when: the test named in check: runs the command on a small store and finds the recent free day now the broker's, the refused one kept and explained, the older day untouched, and a second run asking nothing.
      {id: data-last-month-free-days-asked-of-the-broker-again; outcome: fl; goal: FL; files: desk/backfill.py, tests/unit/test_backfill_again.py; evidence: his-2026-12-29; check: tests/unit/test_backfill_again.py::test_the_last_thirty_days_free_prices_are_asked_of_the_broker_once_and_replaced_where_it_gives_them;
      row: RB-1181;
      priority: normal;
      risk: code;
      size: S;
      model: sonnet}
