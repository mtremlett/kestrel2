- [x] **Each zoo line's RSI is read on its finished fifteen-minute bars, and a crossing is found once**
      {id: paper-rsi-crossing-read; files: desk/rsi_alarm.py, manifest/paper.toml, tests/unit/test_rsi_alarm.py; check: tests/unit/test_rsi_alarm.py::test_a_line_entering_overbought_or_oversold_on_a_finished_bar_alarms_once_until_it_comes_back}
