- [x] The Broker interface names the side of a stop it moves or cancels (coordinator 358, 29 Nov; for
      zoo-own-side): the pretend broker (#2479) and the paper account (paper-side-moves) each move and cancel
      own buyer's side, with tests for a zoo-only line and a desk-plus-zoo line; the paper account is held
      {id: money-side-protocol; after: paper-zoo-stop-rests; files: desk/broker.py, desk/restop.py, desk/simcity_checks.py, tests/unit/test_broker*.py, tests/unit/test_restop*.py, tests/unit/test_rounds*.py, tests/unit/test_day*.py; check: tests/unit/test_broker.py::test_every_restopping_broker_moves_one_sides_stop_alone}
