- [ ] **URGENT No buy for the incubating side goes while its own profit figure is blank** root-blocker row 1294 (RB-1294). URGENT: a loss limit is judged on a figure that is not there. The plan page's PAPER piece 1, ten counted days kept safe.
  Why: the gate before the paper account judges an incubating order by the desk's own figure and never reads the incubating one.
  Must be true: a buy for the incubating side is held while the last record kept has no incubating profit figure, whatever the week. A sale is never held. A record made before the incubating figure was kept (it has a whole profit, and neither an incubating figure nor an incubating worth) behaves as today.
  Seen failing: 2 Jan 2027, two readers answered NOT MET: on main a Friday record with the incubating figure blank and the desk's own figure good lets Monday's incubating buy go.
  Done when: the test named in check places an incubating buy on the Monday after such a Friday and it is refused, with the Friday named; a Friday with the figure, and a record from before the figure was kept, let it go.
  {id: paper-incubating-buy-held-on-a-blank-figure; outcome: fl; goal: FL; files: desk/buy_hold.py, tests/unit/test_buy_hold_incubating.py; evidence: R-MONEY-87; check: tests/unit/test_buy_hold_incubating.py::test_an_incubating_buy_is_held_while_its_own_figure_is_blank;
      row: RB-1294;
      priority: urgent;
      risk: money;
      size: S;
      model: haiku}
