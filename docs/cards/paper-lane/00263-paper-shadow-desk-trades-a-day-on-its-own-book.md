- [ ] **The shadow desk buys and sells by the desk's own daily order code, on a book of its own** Root-blocker row RB-892, his words of 22 December, second of six: it has a book and a pretend broker, and nothing trades on them. Part of the desk's machinery he wants whole by Monday 4 January.
  Must be true: given the day's bars, live prices, rates and limits, the shadow desk hands them to the desk's own order code for the day, with its own book and its own pretend broker. Every rule, limit and refusal is the desk's. The shares in its book are those its broker holds, each with a stop. Asked again the same day it buys nothing twice. It opens no connection, sends no message, and writes only in its own folder.
  Left alone: the order code of the paper desk, which is only called, and the paper account. No file of the paper desk is read or written.
  Seen failing: 2 January 2027, on main at 0aef068b3, by test: the shadow desk has a broker and nothing trades on it.
  Done when: the named test lives two days: five buys, none of them again the same day, a sale on the next, with every connection refused.
  For the builder: the title starts with feat. Tried on main and green in about ten lines. A later card judges the day, another puts every strategy through it.
  {id: paper-shadow-desk-trades-a-day-on-its-own-book; outcome: fl; goal: FL; files: desk/shadow_day.py, manifest/paper.toml, tests/unit/test_shadow_day_trades.py; evidence: his-2027-01-02; check: tests/unit/test_shadow_day_trades.py::test_the_shadow_desk_buys_and_sells_by_the_desks_own_day_on_a_book_of_its_own;
      row: RB-892;
      priority: urgent;
      risk: money;
      size: M;
      model: opus}
