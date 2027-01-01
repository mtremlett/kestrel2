- [ ] **The evening collection keeps the Bank of England's rate, so idle cash is credited its interest** Root-blocker row RB-1275.
  Why: the day works out the interest on idle cash from a small file of dated rates in the desk's own folder. No program writes that file and it is not there, so the interest told is none and he is told each day that no rate is kept.
  Must be true: each evening the collection asks the Bank's own free database for its official rate, with no key, and writes each change as one dated line in the file the day reads, in the desk's folder and not the data folder above it. Days at the same rate add no line. Lines already kept are never rewritten. An answer that is not the Bank's table, holds no number, or is refused leaves the file as it was, and the collection's words say so under the name bank-of-england; it stops no other source and does not change how the run ends. No rate is ever assumed.
  The address, read on 1 January 2027: https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?csv.x=yes&Datefrom=01/Nov/2026&Dateto=now&SeriesCodes=IUDBEDR&CSVF=TN&UsingCodes=Y&VPD=Y&VFD=N . It gave a heading, DATE and IUDBEDR, then a row a working day such as "05 Nov 2026,4", the day the rate rose from 3.75. It refuses Python's own default name with a 403 and answers a plain named reader: send one that names no person and no project.
  Left alone: how interest is worked out and told, and every other source.
  Seen failing: 1 January 2027, on main at 984689e57: the Bank was asked no times in an evening.
  Done when: the named test, on a saved answer and with no network, finds both rates read back by the day's own reader, nothing added the second time, and three bad answers told and keeping nothing.
  For the builder: the title starts with feat. Ask it from the evening command, after the keyed collection. Two of the collector's own tests live an evening and hold that every address asked carries a key: let the Bank's host alone pass that check, and no other.
  {id: data-collector-keeps-the-bank-rate; outcome: ag; goal: AG; files: desk/collector.py, tests/unit/test_collector.py, tests/unit/test_collector_bank_rate.py; evidence: records-2027-01-01; check: tests/unit/test_collector_bank_rate.py::test_the_evening_keeps_the_banks_own_rate_where_the_day_reads_it;
      row: RB-1275;
      priority: normal;
      risk: code;
      size: S;
      model: sonnet}
