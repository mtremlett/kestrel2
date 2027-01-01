- [ ] **URGENT A broker that says it is the paper account is sent, and keeps, no stop for a buy of the five** Part of root-blocker row RB-539, his order O634 (22 Dec): in the test phase the strategies run faithfully, a desk stop is for real money and his own Trading 212 fills.
  Must be true: a broker may say that it is the paper account. Where it says so, a buy by one of the five keeps its size and its rate as today but no stop level, and the pretend broker rests no stop for it. One rule says which buys those are, and both the book and the broker ask it, so a level is never kept without a stop nor a stop rested without a level. A broker that says nothing is not the paper account: every buy rests its stop.
  Unchanged: no broker says so yet, so every order is as today; the live paper door says it in the last of these cards. A zoo buy and any other rule's keep their stops on every account. Real money, his Trading 212 guide, zoo buys, the loss limits, the halts and the kill switch keep everything they have.
  Seen failing: 1 January 2027, on main at fe566ab45, the pretend broker rested a stop, and the book kept its level, for each of the five with the paper account said.
  Done when: the named test sends a buy by each of the five to a broker that is the paper account, one that is not, and one that does not say, and a zoo buy and another rule's to the first.
  For the builder: the title starts with feat; leave the module no longer than you found it, folding as you add; fold an old entry of the lane's notes when adding one.
  {id: money-broker-on-paper-rests-no-stop-for-the-five; outcome: fl; goal: FL; files: desk/broker.py, desk/book.py, desk/book_parts2.py, tests/unit/test_broker_five_no_stop.py; after: money-book-agrees-on-a-five-line-bought-with-no-stop; evidence: his-2026-12-22; check: tests/unit/test_broker_five_no_stop.py::test_broker_on_paper_rests_and_keeps_no_stop_for_a_buy_of_the_five;
      row: RB-539;
      priority: urgent;
      risk: money;
      size: M;
      model: opus}
