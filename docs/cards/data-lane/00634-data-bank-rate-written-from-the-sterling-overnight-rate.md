- [x] **The Bank of England rate is written each night from the sterling overnight rate already collected**
      This is owed piece G1-1, root-blocker row 1275 (RB-1275). It is the cut again of the set-aside box data-collector-keeps-the-bank-rate: the Bank's own address refuses programs, so no new site is asked. The desk already keeps the sterling overnight rate (SONIA), which sits a few hundredths under the Bank Rate, and the Bank Rate moves in quarter points.
      Must be true: the night's roll adds each change of Bank Rate to the file the day's interest reads, read from the kept overnight rate rounded to the nearest quarter point, from 1 January 2026 on; lines already there stay; a figure more than a tenth of a point from any quarter writes nothing and is told as a miss; with no overnight rate held it says so and is no miss.
      Seen failing: on 1 January 2027 the file the day reads is absent and no program writes it, so idle cash is credited no interest.
      Done when: the test shows a night's roll over a planted cut of the overnight rate leaves the day reading both rates from their own dates, and a second roll adds nothing.
      Called by: desk.keeper, the night's roll.
      {id: data-bank-rate-written-from-the-sterling-overnight-rate; outcome: fl; goal: enabler; files: desk/bank_rate.py, desk/keeper.py, manifest/data.toml, tests/unit/test_keeper_bank_rate.py; evidence: records-2027-01-01; check: tests/unit/test_keeper_bank_rate.py::test_the_nights_roll_writes_each_change_of_bank_rate_from_the_kept_overnight_rate;
      row: RB-1275;
      priority: normal;
      risk: code;
      size: M;
      model: sonnet}
