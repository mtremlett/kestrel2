- [x] **The night itself asks how far back the free prices go, so the answer exists without anyone typing** Part of RB-1035, the urgent row on price depth. The command that asks was built and has never been run, so no strategy page waiting for free prices can be told whether its history is long enough.
  Must be true: the night's research refresh asks how far back each wanted series goes when no answer is kept or the kept one is over thirty days old, and a question that cannot be asked that night is said in the night's words and never stops the refresh.
  Seen failing: 28 Dec 2026, the command and its test had landed and no answer had been kept, because nothing on the desk runs it.
  Done when: the test runs a night with no kept answer and sees the question asked, runs it again the same day and sees it not asked, and sees it asked again once the kept answer is over thirty days old.
  {id: data-night-asks-how-far-back-prices-go; outcome: ag; goal: AG; files: lab/universe.py, tests/unit/test_lab_universe_depth.py; evidence: his-2026-12-27; check: tests/unit/test_lab_universe_depth.py::test_the_night_asks_how_far_back_prices_go_when_no_fresh_answer_is_kept;
      row: RB-1035;
      priority: normal;
      risk: code;
      size: S;
      model: sonnet}
