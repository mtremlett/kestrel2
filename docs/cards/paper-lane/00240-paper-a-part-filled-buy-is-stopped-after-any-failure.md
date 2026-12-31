- [ ] **A buy that fills in part is left under its stop whatever goes wrong after it is sent** This is the plan's piece 7, risk and broker faults, on the paper side. Three recent fixes to order placing each closed one way a broker can answer; this one closes the gap for every way at once. Part of RB-249.
  Must be true: once a buy has been sent, any failure that follows (the link lost while waiting for the order, the link lost or silent while the desk reads what happened, a cancel refused or unanswered) leaves the shares already bought under their stop before the failure is raised. The failure still stops the round and is still named; nothing is bought again.
  Seen failing: on 31 Dec 2026 a test on the pretend broker showed it: the link drops after ten shares have filled and no stop is sent for them. Only a refused or unanswered cancel is covered today.
  Done when: the named test shows, on the pretend broker, a ten share part fill left under a stop for ten shares both when the link drops during the wait and when the reading after the cancel gets no answer, with the failure still raised.
  {id: paper-a-part-filled-buy-is-stopped-after-any-failure; outcome: fl; goal: FL; files: desk/placing.py, tests/unit/test_placing_part_lost.py; evidence: his-2026-12-19; check: tests/unit/test_placing_part_lost.py::test_a_part_filled_buy_is_stopped_whatever_fails_after_it_is_sent;
      row: RB-249;
      priority: normal;
      risk: money;
      size: S;
      model: sonnet}
