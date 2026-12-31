- [ ] **The day's own orders are counted by the minute, so the eleventh inside one waits for a later step**
  Root-blocker row RB-789. Part of step 5 of the plan of 31 December: the limits that never run. The send can hold the eleventh order in a minute, but only when it is told the moment, and the day's send never tells it. So the limit has held no real order.
  Must be true: before an order of the day goes to the broker, the day's send counts the orders the desk really sent in the last minute, from the record it already keeps of when each order went to the paper account. With ten there, the order does not reach the broker: its answer names the limit and the moment it may go, and marks it carried, so a later step sends it. With nine, or ten that went before that minute, it goes as today. A desk with no such record, as every rehearsal on the pretend broker is, sends as today. The limit's rule and its words keep their one home. No limit, size or stop changes, and go flat and the kill switch are not touched.
  Seen failing: on 31 December 2026 the paper desk sent an order at 09:01:54 and kept no moment for the limit: the file the send keeps them in has never been made. On main at 6b9e8de91, ten orders on record in the last minute and an eleventh handed to the day's send: it was bought in full.
  Done when: the named test plants ten orders in the last minute and sees the eleventh carried and named, then sees it go with nine, and with ten before the minute.
  {id: money-days-send-counts-the-orders-really-sent; outcome: fl; goal: FL; files: desk/day_send.py, tests/unit/test_day_send_rate.py; evidence: his-2026-12-31; check: tests/unit/test_day_send_rate.py::test_the_eleventh_order_inside_a_minute_waits_for_a_later_step_by_the_days_own_send;
      row: RB-789;
      priority: urgent;
      risk: money;
      size: S;
      model: opus}
