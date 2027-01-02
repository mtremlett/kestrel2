- [x] **URGENT One call of the search reads each line's prices once, however many families it walks** Part of RB-829. URGENT: the search had not ended a stretch for 10.9 hours, and time spent reading the same prices again is time it cannot spare between the heavier jobs.
      Must be true: within one call, a line's prices of one time frame are read from the store once and serve every family walked over that line. What is searched, its order and every figure said stay as they are.
      Seen failing: on 29 December the search was ended by hand again and again with nothing new tried in the family it stood at; the reader keeps only the last four lines, so each family reads every line's prices afresh.
      Done when: the named test walks two families over two lines and each line's prices are read once.
      {id: grid-grind-reads-each-lines-prices-once-a-call; after: grid-daily-line-never-calls-a-bare-gain-a-find; outcome: ag; goal: AG; files: lab/grind.py, tests/unit/test_lab_grind_reads.py; evidence: job-grind; check: tests/unit/test_lab_grind_reads.py::test_one_call_reads_each_lines_prices_once_however_many_families_it_walks;
      row: RB-829;
      priority: urgent;
      risk: code;
      size: S;
      model: sonnet}
