- [ ] **One page lists every strategy in code with its state, its last verdict and why, and none is missing** Root-blocker row RB-1276.
  Why: the ladder's table prints only strategies with an answer kept. One that has never been asked is not on it, and it does not say which are on paper or stopped.
  Must be true: one command writes one page, in the folder of the ladder's answers, headed by how many strategies it holds and when it was made. It has one line for each name the board can be asked, each card's row, each rule of the desk's own, and each name with an answer kept even if its code has gone. Each line says its state (on a paper ticket, stopped on a day and why, or not on paper), then its last verdict and the rungs it failed on in the words the ladder's table uses, or "not judged yet". It judges nothing, asks no price and changes no other file.
  Not covered, and said on the page: the rule sheets not yet coded. They are not in this repository.
  Left alone: every verdict, mark and ticket. Its paper result, its weather and the nightly run are later steps.
  The ladder: these files lie outside its mark, which a trial of this change left the same on main at 984689e57; no answer moves.
  Seen failing: 1 January 2027, on main at 984689e57: no page lists every strategy.
  Done when: the named test, with one strategy on a ticket, one refused, one stopped and the rest never asked, finds every name once with the right words.
  For the builder: the title starts with feat. Call the module strategy_page and the page strategies.md; each strategy's line begins with a dash, its name and a colon. Add the module's one line to the lane's list.
  {id: rungs-strategy-page-names-every-strategy; outcome: ag; goal: AG; files: lab/strategy_page.py, manifest/rungs.toml, tests/unit/test_lab_strategy_page.py; evidence: his-2026-12-28; check: tests/unit/test_lab_strategy_page.py::test_the_page_lists_every_strategy_once_with_its_state_last_verdict_and_why;
      row: RB-1276;
      priority: normal;
      risk: code;
      size: S;
      model: sonnet}
