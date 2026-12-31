- [ ] **The nightly fills replay names a judged strategy's buy that the board never stood behind**
  Root-blocker row RB-1240. Plan of 31 December, item 3: one engine, research tied to the paper day.
  Must be true: beside its line, share and stop, a judged strategy's buy is held to the board's part, from what is already kept. The desk's own record of tickets sent must hold the order, and the board's kept answers must allow the tier written there. The answers that count are the strategy's last one judged on or before the day in the order's id, and every one judged after that day up to the day of the fill, so an answer changed later the same day blames no right buy. A pass needs an answer of passed; a paper trial needs paper trial or passed (a pass whose last year is not yet seen trades as a trial); a top five place needs any answer at all, as its place is not a verdict. A strategy's name is matched as an order's id carries it, and a resent order as the order it resends. Any other buy is named by fill under "rule", with the reason. The buy's first difference alone is told, and every other buy is judged as today. The replay reads only; no order, size, stop, limit or tier changes. A caller that hands over no data folder is answered as today.
  Seen failing: 31 December 2026, on main at ccd8afde9, a buy with no ticket kept for its order, made up with its line, one share and stop right, ends the command 0 with "1 of 1 buys judged, none differs".
  Done when: the named test sees seven right buys end 0, and five wrong ones each end 1 and named: no ticket kept, refused before the buy, allowed only after it, never judged, and a trial written down as a pass.
  {id: money-fills-replay-asks-the-board-of-each-ticket; outcome: fl; goal: FL; files: desk/simcity_fills.py, tests/unit/test_simcity_fills_board.py; evidence: his-2026-12-31; check: tests/unit/test_simcity_fills_board.py::test_a_judged_strategys_buy_the_board_never_stood_behind_is_named;
      row: RB-1240;
      priority: urgent;
      risk: money;
      size: S;
      model: opus}
