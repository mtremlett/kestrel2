- [ ] **December's two price faults are rehearsed: a price told in pence against pounds, and prices collected for the wrong session**
  Root-blocker row RB-1235. The plan of 31 December, step 6: the rehearsals live fifteen of the eighteen faults that cost paper days in December, and faults 1, 11 and 15 have none. Fault 1, a zoo order with no gateway, is the card before this one. The desk handles faults 11 and 15 today; what is missing is the proof, so this card adds rehearsals and changes nothing the desk does.
  Must be true: the list of December's faults names a scene for each of the two. Fault 11: a close told as 5534 pence beside the store's 55.39 pounds is no red in the morning's check, and the day's order goes; a store a hundred times out is still named red. Fault 15: Friday night's collection asks for Friday, Monday's check reads it, and the day's order goes. No limit, size, stop, halt or pass mark changes, and the mark of fifteen stays as it is.
  Seen failing: on main at 607fa5e84 the named test says "faults with no rehearsal named: [11, 15], 15 of 18 lived". The two scenes beside it pass already, as the desk handles both faults.
  Done when: the named test and the two scenes beside it are green, and, with the card before this one landed, the rehearsals' command says 18 of 18.
  {id: money-rehearsals-live-decembers-two-price-faults; outcome: fl; goal: FL; after: money-rehearsal-lives-a-zoo-order-with-no-gateway; files: desk/rehearse.py, tests/unit/test_rehearse_december_prices.py; evidence: his-2026-12-31; check: tests/unit/test_rehearse_december_prices.py::test_the_rehearsals_name_a_scene_for_both_of_decembers_price_faults;
      row: RB-1235;
      priority: urgent;
      risk: money;
      size: S;
      model: opus}
  The builder's note: both scenes are named in the one list, so this is one card and not two. The change is two scene names beside the faults they live, about six lines.
