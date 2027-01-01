- [ ] **URGENT The night takes the hundredfold days in pound lines out of what is read by itself, and says how many jumps are left for a person**
  Root-blocker row RB-854. The step that withdraws a short hundredfold there and back in a pound line is built, but no job runs it, so the days in pence are still read by the backtests.
  Must be true: the research list's nightly refresh runs the repair command's hundredfold step, told to write, once over every line the store holds, in the same stage as its mend of the dollar days and whether or not the broker answered. The night's line says how many days it withdrew, in the words "N days a hundredfold", and then the step's own closing count of the moves over three times left and on how many lines. A step that refuses is said in the night's line with its reason, and the rest of the night goes on. The rows stay in the store. A large move that lasts, a fourfold crash and a dollar line's wild day stay as held: the step's own judge decides, and no limit in it is changed.
  Seen failing: on main at 374c93be8 the named test runs the night over a store with three days in pence, and all three are still read.
  Measured with every file opened read only on 1 January 2027: the step would withdraw 279 days on 39 London lines, every one a broker day in pence between archive days in pounds.
  For the builder: run the step as the command does, with no second finder, keep its many printed lines out of the night's output, and give it a price source that is never asked. The change fits in the dollar days' module alone; the night's own module stands at its line limit, so leave it. Title the change feat(data).
  Done when: the named test finds the three days withdrawn with their rows kept, every other day still read, the counts in the night's line, and a second night changing nothing.
  {id: data-night-withdraws-the-hundredfold-days-by-itself; outcome: fl; goal: FL; files: lab/universe_dollars.py, tests/unit/test_lab_universe_dollars_hundredfold.py; evidence: records-2026-12-30; check: tests/unit/test_lab_universe_dollars_hundredfold.py::test_the_night_withdraws_a_hundredfold_there_and_back_and_keeps_every_real_move;
      row: RB-854;
      priority: urgent;
      risk: code;
      size: S;
      model: sonnet}
