- [ ] **One command names each day whose opening price with dividends in is false, for any American fund asked** Part of RB-1104. Strategies for falling markets buy at the next open and are refused for a handful of bad opening prices, and nobody can list the days that need asking again.
  Must be true: asked for a fund, the command names every day whose opening price with dividends in is outside that day's range, or does not stand to the close as the traded open stands to the traded close within two in a hundred, and says so plainly when there is none. It reads only and changes no price.
  Seen failing: on 28 Dec 2026 the strategy board refused rows on SH for 3 bad opening prices, and on FXY and UUP for 1 each, naming only the first day it met.
  Done when: the test keeps a made-up fund with one false opening price, asks the command and reads that one date, then mends the price and reads that there is none.
  {id: data-command-names-each-funds-false-opening-prices; outcome: ag; goal: AG; files: lab/universe_history.py, tests/unit/test_lab_universe_history_opens.py; evidence: his-2026-12-23; check: tests/unit/test_lab_universe_history_opens.py::test_the_command_names_each_false_opening_price_with_dividends_in;
      row: RB-1104;
      priority: normal;
      risk: code;
      size: S;
      model: sonnet}
