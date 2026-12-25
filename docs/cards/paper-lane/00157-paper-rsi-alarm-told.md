- [x] **The RSI alarms reach the operator's Telegram, once each, in market hours**
      {id: paper-rsi-alarm-told; after: paper-rsi-crossing-read; files: desk/running.py, desk/rsi_alarm.py, tests/unit/test_running.py, tests/unit/test_rsi_alarm.py; check: tests/unit/test_running.py::test_each_rsi_alarm_is_told_once_in_market_hours_and_never_stops_a_trade}
