- [ ] **One command asks the paper broker how it lists each wanted line and keeps every answer** Root-blocker row RB-1128, his words of 28 December: a hundred tickers, each accepted by the broker.
  Must be true: the command takes each share the wanted list names, London and American, and asks the paper broker how it lists it, a few at a time, keeping each answer with the day it was asked: its number, exchange, unit and price steps, or why it is not listed. A broker that goes silent ends the run in failure with what was answered kept, and the next run asks only the rest. It sends no order, and no wanted line becomes tradable by it.
  The answers are wanted.json in the folder of the days' listings. Left alone: the day's own listings and every traded line. The quote that proves each line needs an open market and is a later step.
  Seen failing: 2 January 2027, on main at 0aef068b3, by test: nothing asks the broker about a wanted line.
  Done when: the named test has a pretend broker that refuses one share and goes silent part way: the runs that follow end with every share answered, none of them a line the desk can trade.
  For the builder: the title starts with feat. Call the function wanted; it takes the desk's folder and the time. Tests never use the network.
  {id: paper-broker-is-asked-of-each-wanted-line-by-one-command; outcome: ag; goal: AG; files: desk/listing.py, tests/unit/test_listing_wanted.py; after: data-london-shares-wanted-listed-beside-the-american; evidence: his-2027-01-02; check: tests/unit/test_listing_wanted.py::test_one_command_asks_the_broker_of_each_wanted_line_and_keeps_every_answer;
      row: RB-1128;
      priority: normal;
      risk: code;
      size: M;
      model: sonnet}
