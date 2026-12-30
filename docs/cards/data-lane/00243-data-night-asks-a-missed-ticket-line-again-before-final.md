- [ ] **A ticket line the broker missed is asked of the broker again before the night calls the tickets' lines final** Part of RB-1215. Must be true: when the broker is not reached or not heard for a line the tickets or the desk's rules read, the night asks the broker for that line once more, inside the time it already allows for asking, before it says those lines are final and before it asks for any other line. Seen failing: on 30 Dec the night's work asked a missed ticket line again only after every other line, on a night that ran over five hours, so a line could be called final on a free price and be changed hours later. Done when: the named test shows a ticket line the broker missed at first is asked again and held as the broker's own price before any other line is asked.
      {id: data-night-asks-a-missed-ticket-line-again-before-final; outcome: fl; goal: FL; files: lab/universe.py, lab/universe_broker.py, tests/unit/test_lab_universe_tickets_missed.py; evidence: records-2026-12-30; check: tests/unit/test_lab_universe_tickets_missed.py::test_a_ticket_line_the_broker_missed_is_asked_again_before_the_tickets_lines_are_final;
      row: RB-1215;
      priority: normal;
      risk: code;
      size: M;
      model: sonnet}
