- [ ] **URGENT One command asks kept answers again and names every one that is not given again** Root-blocker row RB-1270, the code audit's nightly replay. Attack test: prices corrected under a kept answer.
  Why: the audit asked every kept answer again by hand and found none changed. Nothing does so by itself, so a fault in the code or a corrected price would go unseen.
  Must be true: the command asks again, through the board's one door with the last year sealed, every pass and paper trial, every answer a data rung left without a verdict, and ten refusals drawn by the day's date. It works in a folder of its own with the same earlier answers beside it, and writes nothing on the kept ones. It says how many came out the same, then a line for each that did not: the name, CHANGED, what it was and is, and whether its prices changed; or NOT ANSWERED and why. It ends with a fault when there is any such line.
  How it stands with his hold (O953): built now and run on made-up answers alone. It judges real strategies, so no job calls it and nobody runs it on the real answers while the hold stands. When the hold lifts the supply seat asks the runner for its nightly job; until then it is a hand command, and its line in the lane's list says so.
  Left alone: every answer, ticket and mark. It asks again and decides nothing.
  The ladder's mark: does not move.
  Seen failing: 1 January 2027, on main at 4613a32ec: nothing asks a kept answer again.
  Done when: the named test finds one answer the same, then CHANGED once its prices are corrected, ten of fourteen refusals asked and others on another night, one without a verdict always asked, and the kept files the same to the byte.
  For the builder: the title starts with feat. It needs lab.judge_final.final as the card on refusing data rungs leaves it: that is what gives the answers left without a verdict. It needs lab.judge_told.told to keep the digest of the prices, as the card on the ladder's mark leaves it. Call the module judge_replay; its main takes the data folder, the price door and the time.
  {id: rungs-kept-answers-asked-again-each-night; outcome: ag; goal: AG; files: lab/judge_replay.py, manifest/rungs.toml, tests/unit/test_lab_judge_replay.py; after: rungs-prices-a-data-rung-refuses-give-no-verdict, rungs-mark-covers-every-file-an-answer-passes-through; evidence: his-2027-01-01; check: tests/unit/test_lab_judge_replay.py::test_the_replay_names_each_kept_answer_that_is_not_given_again;
      row: RB-1270;
      priority: urgent;
      risk: money;
      size: M;
      model: sonnet}
