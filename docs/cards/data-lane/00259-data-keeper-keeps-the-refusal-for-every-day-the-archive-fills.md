- [x] **Every daily price the keeper takes from the free archive keeps the broker's words for not giving it** Part of RB-1181. His order that the broker is asked first and that no fallback loses its reason; a step of the urgent rows he ordered built on 1 January.
  Must be true: when the broker refuses a watched line and the free archive fills it, every day so filled is kept with the broker's own words, not only the newest day.
  Seen failing: on 1 January 2027 a reading of main found the keeper keeps the reason for its newest day only, so every older day it takes from the archive says nothing of why the broker did not give it.
  Done when: the test gives the keeper a broker that refuses and an archive holding many days, and every day held from the archive carries the broker's words; today only one day does.
  {id: data-keeper-keeps-the-refusal-for-every-day-the-archive-fills; outcome: fl; goal: FL; files: desk/keeper.py, tests/unit/test_keeper_fallback_every_day.py; evidence: his-2026-12-29; check: tests/unit/test_keeper_fallback_every_day.py::test_every_day_the_keeper_takes_from_the_archive_keeps_the_brokers_words;
      row: RB-1181;
      priority: normal;
      risk: code;
      size: S;
      model: sonnet}
