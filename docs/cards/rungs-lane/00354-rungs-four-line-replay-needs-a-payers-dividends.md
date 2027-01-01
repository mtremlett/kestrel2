- [x] **STALL The four-line holding's replay keeps nothing while a fund that pays out has no history with its dividends in**
  Row RB-1244. The whole-pot test the A-GATE reads starts from this replay's days, and they are kept once, never written over.
  Must be true: asked at the true costs or at twice, and before anything is replayed or kept, the replay ends with a ValueError while a line that pays out has no history with its dividends in. The words name each such line and say its dividends are what is missing. No file is made or changed, not even one that agrees with an earlier answer. A line that pays nothing is replayed on its traded prices and named, as today, and a replay whose payers are all held gives the same answer as today. Asked for the word paper, the command does what it does today.
  Who pays out is read at each run from the research list's one list of the London funds that pay, LONDON_ADJUSTED, kept by the DATA lane. Import the research list as a module and only read it. Nothing in it changes, and no fund is named in the replay for paying or not.
  One test that stands on main changes its made-up store: the line it leaves without dividends is the long US government bond fund, which pays out, so the replay would rightly refuse it. Make it the commodity fund, which is not on that list, and keep every assertion. Two other test files and the pot file's test borrow that store and need no edit.
  Seen failing: on main at 644a8d222 the replay with no dividends held for the bond fund said one line, went on at traded prices and kept both its files: "DID NOT RAISE ValueError".
  Done when: the named test replays with only the commodity fund's dividends missing and the answer is kept; then with the bond fund's missing, at true costs and at twice, it is refused by name with no file made; then, the list changed to name the commodity fund alone, the refusal follows the list.
  {id: rungs-four-line-replay-needs-a-payers-dividends; outcome: ag; goal: AG; files: lab/balanced_replay.py, tests/unit/test_lab_balanced_replay.py, tests/unit/test_lab_balanced_replay_payers.py; evidence: records-2027-01-01; check: tests/unit/test_lab_balanced_replay_payers.py::test_nothing_is_kept_while_a_paying_line_has_no_dividends_in_history;
      row: RB-1244;
      priority: urgent;
      risk: money;
      size: S;
      model: sonnet}
