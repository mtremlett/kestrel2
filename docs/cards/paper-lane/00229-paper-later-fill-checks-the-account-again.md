- [x] **A buy that fills further after the day's clean check has the account checked again at once, so its stop can grow to every share** Part of RB-249.
  Must be true: when a step of the desk first learns of a fill the ledger did not hold, it sets the paper account against the book again in that same step, though that morning's check was clean and no round is due, so a stop short of the shares held is put right; a step that learns of nothing new does not check again.
  Seen failing: 31 Dec 2026, on main a step that takes in a later fill of a buy after a clean check trusts that check and goes on, leaving the new shares without a stop until the next round.
  Done when: the test runs one step with nothing new and sees no new check, then one in which a further fill of a held buy arrives and sees the account checked.
  {id: paper-later-fill-checks-the-account-again; outcome: fl; goal: FL; files: desk/running.py, tests/unit/test_running_later_fill.py; evidence: his-2026-12-19; check: tests/unit/test_running_later_fill.py::test_a_further_fill_after_the_clean_check_has_the_account_checked_again;
      row: RB-249;
      priority: normal;
      risk: money;
      size: S;
      model: sonnet}
