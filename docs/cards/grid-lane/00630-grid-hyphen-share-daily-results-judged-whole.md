- [x] **A share with a hyphen in its name is judged by its own whole name, so the search's daily results no longer end red** Part of RB-1299. The next whole search slice must count, so the search can feed the strategy judge. It replaces the premise of the set-aside grid-hyphen-names-read-whole-and-old-results-set-by, whose run stopped because it changed the search-order program, which has had too many recent fixes for a builder to change again. This box leaves that program untouched and mends only the judging of kept results. Results for earlier prices are already passed over. Shorter-than-daily results of these shares are still left unjudged and stay open on the row. The judging program must come out no longer than it went in.
      Must be true: a daily kept result of a share whose name holds a hyphen is judged on that share's own prices and its find joins the ladder's waiting list; a name that is no researched or held share is still refused and still ends red.
      Seen failing: on 2 Jan 2027 at 05:56 the search ran all its waves and ended red, six of its eight refused files being hyphenated shares read as a shorter name.
      Done when: the test plants daily results for a New York and a London share with hyphens and one for a name no share has; only the last is refused, and both real shares reach the waiting list.
      {id: grid-hyphen-share-daily-results-judged-whole; outcome: ag; goal: AG; files: lab/grid_queue.py, tests/unit/test_lab_grid_queue.py; evidence: his-2027-01-01; check: tests/unit/test_lab_grid_queue.py::test_a_share_with_a_hyphen_in_its_name_is_judged_by_its_whole_name;
      row: RB-1299;
      priority: normal;
      risk: code;
      size: S;
      model: sonnet}
