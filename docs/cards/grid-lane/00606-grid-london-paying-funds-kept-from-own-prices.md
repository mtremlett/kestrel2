- [ ] **URGENT The paying London funds are kept with their dividends in, made from the desk's own prices** Part of RB-1219. URGENT: no London strategy row on a paying fund can be answered while none is held with its dividends in.
  Must be true: for the FTSE 100, S&P 500, Nasdaq 100 and long US government bond funds traded in London, the search job keeps each day, before it searches, a second history with dividends in: the desk's own traded price, raised or lowered only by the dividend step the free archive shows, from the first day both hold. A broker close a little off the archive's does not stop it. A dividend step of more than a tenth, as a pence payment read as pounds would be, keeps nothing of that fund and names it. A fund with no traded price held is not asked for. Funds that pay nothing are other cards' work. Called by: lab.grind, the search job's own command.
  Seen failing: 30 Dec 2026, read on the desk's store: all four funds hold thousands of days as traded and not one day with dividends in, though the night asks for them.
  Done when: the named test runs the search job on a made-up store and a made-up archive: a fund paying five pence gains five pence a share, a broker close that differs a little is still kept, and a fund with a hundredfold step is named and not kept.
  goal: AG
  {id: grid-london-paying-funds-kept-from-own-prices; outcome: ag; goal: AG; files: lab/london_dividends.py, lab/grind.py, manifest/grid.toml, tests/unit/test_lab_london_dividends.py; evidence: his-2026-12-27; check: tests/unit/test_lab_london_dividends.py::test_the_search_job_keeps_a_paying_london_fund_with_its_dividends_in;
      row: RB-1219;
      priority: urgent;
      risk: code;
      size: M;
      model: haiku; waits: 2027-01-14}
  The builder's note: the list of funds is a constant of the new module (ISF, VUSA, EQQQ, IDTL on LSE). Ask the archive through desk.archive.fetch, looked up at call time, once for the plain line and once for its adjusted twin; keep with desk.archive.keep_reference under the symbol ending desk.lines.TAG. Ask at most once a day for each fund. Existing search-job tests stay off the network because their stores hold none of these funds.
