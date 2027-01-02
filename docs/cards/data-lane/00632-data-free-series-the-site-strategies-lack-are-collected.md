- [ ] **The free official series that saved strategy pages lack are collected each evening** Part of RB-483. A step of the goal for the data those pages need.
  Must be true: the evening collection keeps Japan's ten-year government yield, short interest rates for Brazil and Mexico, the daily Brazilian and Mexican currency rates, the inflation-adjusted trade-weighted value of nine currencies, American consumer confidence and the monthly copper price, beside all it keeps today.
  Seen failing: on 1 January 2027 the list of series the saved strategy pages need showed these as not held or only partly held, and the evening collection asks for none of them.
  Done when: the named test runs the evening collection with a made-up answer and finds every one of these series kept.
  The sixteen ids, each read on FRED's own public series file on 1 January 2027: IRLTLT01JPM156N, IR3TIB01MXM156N, IRSTCI01BRM156N (overnight money, not three months: the three-month id for Brazil gave no file), DEXBZUS, DEXMXUS, RBUSBIS, RBAUBIS, RBBRBIS, RBCABIS, RBCHBIS, RBXMBIS, RBGBBIS, RBMXBIS, RBJPBIS, CSCICP03USM665S (ends January 2024: history only) and PCOPPUSDM (monthly only; the copper page asks for daily, so that need stays open).
  Add them beside the ids already fetched. Nothing is bought. The card's result names what stays missing from the list in strategies/_qs_pages/data_held.csv of the notes: the European and Indian indexes, bitcoin, sugar, minute futures prices, the two sentiment surveys, index membership, release and event dates, and the funds not held.
  {id: data-free-series-the-site-strategies-lack-are-collected; outcome: ag; goal: AG; files: desk/collector.py, tests/unit/test_collector_site_series.py; evidence: his-2026-12-22; check: tests/unit/test_collector_site_series.py::test_the_series_the_saved_strategy_pages_lack_are_kept;
      row: RB-483;
      priority: normal;
      risk: code;
      size: S;
      model: sonnet}
