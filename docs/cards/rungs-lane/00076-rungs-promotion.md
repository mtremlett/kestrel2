- [x] Before paper: a kill condition declared for each strategy; promotion only after at
      least thirty effective paper trades, net positive (STR-17, LAD-11). Built:
      The desk reads it: the ladder writes KILLED (rungs-killed-file, #3956) and a round hands the day the killed
      strategies, so a killed one buys nothing (money-rounds-read-killed, #3917; R-RUNGS-7 met). Its check passes on
      main (#3972, 10:52); a real candidate's kill numbers come with the first ladder-passed rule, the ladder job's
      {id: rungs-promotion; files: lab/promotion.py, tests/unit/test_lab_promotion.py; after: rungs-killed-file; check: tests/unit/test_lab_promotion.py::test_a_candidate_declares_its_kill_numbers}
