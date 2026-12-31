- [ ] **A share the zoo buys of a line the desk holds stays out of the desk's own day**
  Part of RB-737. The plan page's MONEY piece 5, the limits on the order path: its next step.
  Must be true: each side's day is made of its own fills and its own shares, by the one rule that already says how many shares each side holds. A buy falls on the side that sent it, whoever held the line first; a sale falls on the side whose shares it sells. So a zoo share bought beside the desk's never touches the desk's profit, costs or worth for the day, nor the loss the desk's limits read from them. The fill stays in the one ledger, which is set against the broker's whole account, and its money stays on the zoo's side. A stranger's shares adopted onto a held line stay with the side that held it, as today, and a sale under any id of shares another side holds stays with that side. The sides still add up to the whole. No order, size, stop or limit changes.
  Seen failing: 31 December 2026, on main at 019ff3f17: the desk holds ten shares and the zoo's round buys one more. The desk's day reads 386.82 pounds and a worth of 990; without the zoo's share it reads 398.13 and 900. The zoo's own day reads nothing. It happened once on paper, on VHYG from 7 to 11 December.
  Done when: the named test lives two days with the zoo's share bought then sold, and the same two days without it: the desk's two days are the same to the penny, the zoo's loss is on the zoo's side, and the zoo's fills are still in the ledger.
  Free to build since 31 December: the failure patterns now name why the ledger's fills module keeps breaking (pattern 29, #9405), so the churn guard that stopped the first build passes, and that finished work is kept whole on the lane's branch money-1231-223613-s1, to start from.
  {id: money-zoo-share-stays-out-of-the-desks-own-day; outcome: fl; goal: FL; files: desk/book_fills.py, desk/day_money.py, tests/unit/test_book_fills_sides.py; evidence: his-2026-12-31; check: tests/unit/test_book_fills_sides.py::test_a_zoo_share_of_the_desks_line_never_enters_the_desks_own_day;
      row: RB-737;
      priority: normal;
      risk: money;
      size: M;
      model: sonnet}
