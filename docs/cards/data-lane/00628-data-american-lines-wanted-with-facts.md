- [ ] **The American shares and funds wanted on paper are listed with their facts and where each was read, and none can be traded from the list** Root-blocker row RB-1128, first step of its American half. His words of 28 December: go with a hundred tickers, fifty in London and fifty American.
  Why: nine American lines can be traded on paper and nothing says which others are wanted, so the broker cannot be asked about them. This is the list alone. Asking the broker, the quotes, and letting any be traded are later steps, and the quotes need open markets.
  Must be true: one list named AMERICAN in a module of its own, which with the nine held comes to fifty. Each entry has its symbol, its name, its exchange, whether it is a share or a fund, its market and currency, the source it was read from and the day. An entry is a plain record, not a line of the instrument master, so no order can name it.
  The lines. Listed on NASDAQ: MSFT AMZN GOOGL META AVGO NFLX COST WMT PEP, and the funds TLT IEF. On NYSE: JPM BAC GS V MA JNJ UNH LLY PFE MRK ABBV XOM CVX CAT BA GE HD PG KO DIS NKE. On ARCA, all funds: IWM DIA GLD SLV USO UUP XLE XLF EEM. They are large companies of many trades, and the funds the coded strategies name most; no strategy's result was looked at. Whether the account may buy the American funds is not known: the broker is asked in a later step, and one it refuses leaves the list.
  The source: the public symbol directory at nasdaqtrader.com, two plain text files, nasdaqlisted and otherlisted, free and with no key. Read on 1 January 2027, in the files made the evening before, it held every one of these lines with the exchange given here.
  Left alone: the instrument master, every line traded today, and the store. No international number of any fund goes in the list: a guard keeps those in the master alone.
  Seen failing: 1 January 2027, on main at 984689e57: no list of the American lines wanted.
  Done when: the named test finds each line once with its facts and source, none of them tradable. It never uses the network.
  For the builder: the title starts with feat. Call the module lines_wanted. Copy each name from the directory, never from memory. Add the module's one line to the lane's list.
  {id: data-american-lines-wanted-with-facts; outcome: ag; goal: AG; files: desk/lines_wanted.py, manifest/data.toml, tests/unit/test_lines_wanted_us.py; evidence: his-2026-12-28; check: tests/unit/test_lines_wanted_us.py::test_the_american_lines_wanted_have_their_facts_and_source_and_none_can_be_traded;
      row: RB-1128;
      priority: normal;
      risk: code;
      size: S;
      model: sonnet}
