- [x] Each rule's hold limit from its own sell logic (STP-11, SIZ-09; split from money-time-gaps by hub-split, 28 Nov):
      {id: money-hold-limits; waits: 2026-11-29; after: money-epon-room; files: desk/strategy.py, tests/unit/test_strategy.py, tests/unit/test_strategy_hold.py,
      desk/eponymous_*.py, tests/unit/test_eponymous*.py, desk/grimes.py, desk/grimes_parts.py, tests/unit/test_grimes*.py,
      tests/scenes/test_scenes.py; check: tests/unit/test_strategy_hold.py::test_every_rule_declares_a_hold_limit_from_its_own_sell_logic}
      limits move what they need into desk/grimes_parts.py (manifest row claimed); desk/ room comes from money-epon-room, above it in this book)
