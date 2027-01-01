- [x] **URGENT A zoo order that meets a gateway it cannot connect to is rehearsed through the desk's own step: he is told, the kill switch stays off, and the order goes at the next round**
  Part of RB-1235. The first of the three December faults that have no rehearsal; URGENT because it is a plain step of the plan's piece on broker faults and a paper day can be lost to it again unseen. The other two faults are cards of their own.
  Must be true: when the gateway cannot be reached just as the zoo's order is due, after the desk's own order has gone, the zoo's order costs at most that one round, he or the desk's record is told why, nothing is booked, the kill switch is not pulled, and the zoo's order is sent at the next round once the gateway answers. The count of December's faults names this rehearsal for the first of them. No limit, size, stop or trading rule changes.
  Seen failing: 31 Dec 2026, the desk's own count reads 15 of 18 and names "1 Dec: a zoo order failed, the gateway unable to connect" as having no rehearsal. The scene was lived on main the same evening: the desk already behaves as above, so only its place in the count is missing.
  Done when: the test lives both moments the link can be lost, as the order is asked after and as it is about to be sent, on the scripted broker; both pass, and the count names the scene for the first fault, so it reads one more than today.
      {id: money-rehearsal-lives-a-zoo-order-with-no-gateway; outcome: fl; goal: FL; files: desk/rehearse.py, tests/unit/test_rehearse_december_zoo.py; evidence: his-2026-12-22; check: tests/unit/test_rehearse_december_zoo.py::test_a_zoo_order_the_gateway_cannot_take_is_told_and_goes_at_the_next_round;
      row: RB-1235;
      priority: urgent;
      risk: money;
      size: S;
      model: haiku}
