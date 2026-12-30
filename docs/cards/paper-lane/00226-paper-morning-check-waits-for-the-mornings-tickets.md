- [ ] **URGENT The morning check does not call the paper tickets stale while this morning's tickets are still due** Its row RB-1216: the morning check runs before the morning's ticket hand-over has arrived and calls yesterday's tickets a fault. Mends the first fault of the set-aside red job job-preflight-red2-2202232606.
  Must be true: before London opens, tickets one session behind, where the missing session was yesterday, are said as still due, with both days and that nothing is bought on them until the new ones arrive; from the London open on, or when they are older than that, the check still says not ready as it does today. What may be bought does not change.
  Seen failing: 30 December 2026, the check at 07:47 said not ready because the tickets were of 28 December and 29 December was wanted; the tickets of 29 December were on file at 08:05.
  Done when: the named test runs the morning check before London opens with tickets one session behind and finds them said as still due among the ready checks, then runs it after the open and finds them not ready.
  {id: paper-morning-check-waits-for-the-mornings-tickets; outcome: fl; goal: FL; files: desk/command.py, tests/unit/test_command_preflight_tickets_due.py; evidence: job-preflight-red2-2202232606; check: tests/unit/test_command_preflight_tickets_due.py::test_tickets_still_due_this_morning_are_not_called_stale_before_london_opens;
      row: RB-1216;
      priority: urgent;
      risk: money;
      size: S;
      model: haiku}
