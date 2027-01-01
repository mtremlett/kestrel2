- [x] **A buy that fills in part is left under its stop even when the link or the broker's answer is lost** This is the plan's piece 7, risk and broker faults, on the paper side. Part of RB-249. Replaces paper-a-part-filled-buy-is-stopped-after-any-failure.
  Must be true: once a buy has been sent, any failure that follows (the link lost while waiting for the order, the link lost or silent while the desk reads what happened, a cancel refused or unanswered) leaves the shares already bought under their stop before the failure is raised. The failure still stops the round and is still named; nothing is bought again.
  Seen failing: on 31 December 2026 a trial on the pretend broker showed the link dropping after ten shares had filled and no stop sent for them. On 1 January 2027 the first repair failed its checks, because an older trial of a lost link gives the broker no account answer to read afterwards and its file was not the card's to change.
  Done when: the named test shows, on the pretend broker, a ten share part fill left under a stop for ten shares both when the link drops during the wait and when the reading after the cancel gets no answer, with the failure still raised; and the older lost link trial, given the account answer the desk now asks for, still shows the order as unknown with the kill switch left off.
  The first repair is in pull request 9433: start from its change and its test. Give that older lost link trial the further answers, keeping every assertion it makes.
  {id: paper-part-filled-buy-stopped-when-the-link-or-answer-is-lost; outcome: fl; goal: FL; files: desk/placing.py, tests/unit/test_placing_part_lost.py, tests/unit/test_paper_contract.py; evidence: his-2026-12-19; check: tests/unit/test_placing_part_lost.py::test_a_part_filled_buy_is_stopped_whatever_fails_after_it_is_sent;
      row: RB-249;
      priority: normal;
      risk: money;
      size: S;
      model: sonnet}
